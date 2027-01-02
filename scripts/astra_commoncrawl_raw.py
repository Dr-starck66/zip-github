import requests,json,hashlib,gzip,bisect,datetime,concurrent.futures,re
from urllib.parse import urlparse
import base64
base="https://data.commoncrawl.org/"
CHUNK=65536
def read_range(path,start,end,log):
    url=base+path
    event={"path":path,"start":start,"end":end}
    log.append(event)
    try:
        with requests.get(url,headers={"Range":f"bytes={start}-{end}","Accept-Encoding":"identity","User-Agent":"ASTRA archive metadata research"},timeout=(8,20),stream=True) as resp:
            event.update(http=resp.status_code,contentRange=resp.headers.get("Content-Range"))
            if resp.status_code!=206 or not re.fullmatch(rf"bytes {start}-{end}/\d+",event["contentRange"] or ""):raise ValueError("range not honored")
            b=resp.raw.read(end-start+2,decode_content=False)
            if len(b)!=end-start+1:raise ValueError("length mismatch")
            event.update(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
            return b
    except Exception as e:
        event["error"]=str(e)[:200];raise
def scan(spec, host, path):
    host = host.lower().removeprefix('www.')
    assert re.fullmatch(r'[a-z0-9.-]+',host) and path.startswith('/')
    prefix=(','.join(reversed(host.split('.'))) + ')' + path).encode('utf-8')
    coll,size=spec["collection"],spec["size"]
    root=f"cc-index/collections/{coll}/indexes/"
    out={"collection":coll,"size":size,"ranges":[],"blocks":[],"matches":[]}
    cache={}
    try:
        def chunk(i):
            if i not in cache:
                start=i*CHUNK; end=min(size-1,start+CHUNK-1)
                b=read_range(root+"cluster.idx",start,end,out["ranges"])
                # Only complete lines, discard uncertain endpoints.
                lines=b.split(b"\n")
                if i:lines=lines[1:]
                if end!=size-1:lines=lines[:-1]
                parsed=[l.split(b"\t") for l in lines if l.strip()]
                assert parsed and all(len(l)>=4 for l in parsed)
                keys=[l[0] for l in parsed]
                assert keys==sorted(keys)
                cache[i]=parsed
            return cache[i]
        n=(size+CHUNK-1)//CHUNK
        def lower(target):
            lo,hi=0,n
            while lo<hi:
                mid=(lo+hi)//2
                if chunk(mid)[0][0]<target:lo=mid+1
                else:hi=mid
            return lo
        left=lower(prefix);right=lower(prefix+b"\xff")
        a=max(0,left-2); z=min(n,right+1)
        assert 0<z-a<=16,(a,z)
        start=a*CHUNK;end=min(size-1,z*CHUNK-1)
        b=read_range(root+"cluster.idx",start,end,out["ranges"])
        lines=b.split(b"\n")
        if start:lines=lines[1:]
        if end!=size-1:lines=lines[:-1]
        rows=[l.split(b"\t") for l in lines if l.strip()]
        keys=[r[0] for r in rows]
        assert keys==sorted(keys) and keys[0]<prefix and keys[-1]>=prefix+b"\xff"
        lo=bisect.bisect_left(keys,prefix)-1;hi=bisect.bisect_left(keys,prefix+b"\xff")
        out["boundaryKeys"]=[keys[lo].decode(),keys[hi].decode()]
        out["selectedBlocks"]=hi-lo
        assert 0<hi-lo<=30
        for line in rows[lo:hi]:
            shard=line[1].decode();offset=int(line[2]);length=int(line[3])
            assert re.fullmatch(r"cdx-\d+\.gz",shard) and 0<length<=4000000
            blob=read_range(root+shard,offset,offset+length-1,out["ranges"])
            entries=gzip.decompress(blob).splitlines()
            block={"shard":shard,"offset":offset,"length":length,"entries":len(entries),"targetEntries":0}
            out["blocks"].append(block)
            for e in entries:
                if not e.startswith(prefix):continue
                block["targetEntries"]+=1
                key,stamp,payload=e.split(b" ",2);x=json.loads(payload)
                u=urlparse(x.get("url",""))
                if (u.hostname or '').removeprefix('www.') == host and u.path == path and not u.query:
                    x["captureTimestamp"]=stamp.decode();out["matches"].append(x)
        out["status"]="scanned"
    except Exception as e:out["status"]="partial";out["error"]=type(e).__name__+": "+str(e)[:250]
    return out

def collection_spec(collection):
    assert re.fullmatch(r"CC-MAIN-\d{4}-\d{2}",collection)
    path=f"cc-index/collections/{collection}/indexes/cluster.idx"
    with requests.get(base+path,headers={"Range":"bytes=0-0","Accept-Encoding":"identity","User-Agent":"ASTRA archive metadata research"},timeout=(8,20),stream=True) as resp:
        assert resp.status_code==206
        m=re.fullmatch(r"bytes 0-0/(\d+)",resp.headers.get("Content-Range",""))
        assert m and len(resp.raw.read(2,decode_content=False))==1
        return {"collection":collection,"size":int(m[1])}

def retrieve(record):
    """Return original HTML privately and metadata; not an indexability decision."""
    x=record; log=[]
    assert x.get("status")=="200"
    offset,length=int(x["offset"]),int(x["length"])
    assert 0<length<=2000000 and x["filename"].startswith("crawl-data/")
    assert re.fullmatch(r"crawl-data/[a-zA-Z0-9_./-]+\.warc\.gz",x["filename"]) and ".." not in x["filename"]
    raw=gzip.decompress(read_range(x["filename"],offset,offset+length-1,log))
    header,_,rest=raw.partition(b"\r\n\r\n")
    h={k.decode().lower():v.strip().decode() for l in header.splitlines()[1:] if b":" in l for k,v in [l.split(b":",1)]}
    assert h["warc-target-uri"]==x["url"] and h["warc-type"]=="response" and not h.get("warc-truncated")
    block=rest[:int(h["content-length"])]
    assert len(block)==int(h["content-length"])
    http,_,html=block.partition(b"\r\n\r\n")
    assert re.match(br"HTTP/\d(?:\.\d)? 200\b",http)
    digest=lambda b:base64.b32encode(hashlib.sha1(b).digest()).decode()
    assert digest(html)==x["digest"]
    assert h["warc-payload-digest"].upper()=="SHA1:"+x["digest"].upper()
    assert digest(block)==h["warc-block-digest"].split(":")[-1].upper()
    return html,{"source":"commoncrawl-raw-warc","url":x["url"],"captureTimestamp":x["captureTimestamp"],"warcSha256":hashlib.sha256(raw).hexdigest(),"htmlSha256":hashlib.sha256(html).hexdigest(),"index":x,"ranges":log,"indexable":False,"status":"original-response-verified"}

def lookup(url,collections,limit=1):
    """Bounded exact path lookup, no inference from transport failures."""
    u=urlparse(url)
    assert u.scheme in ("http","https") and u.hostname and not u.query and not u.fragment
    assert 1<=limit<=5 and 1<=len(collections)<=3
    scans=[];captures=[]
    for coll in collections:
        try:
            result=scan(collection_spec(coll),u.hostname,u.path or "/")
            scans.append(result)
            for x in result["matches"]:
                if x.get("status")!="200":continue
                try:
                    html,proof=retrieve(x); captures.append(proof)
                except Exception as e:
                    result.setdefault("warcErrors",[]).append(type(e).__name__+": "+str(e)[:200])
                if len(captures)>=limit:return {"url":url,"captures":captures,"scans":scans}
        except Exception as e:scans.append({"collection":coll,"status":"partial","error":type(e).__name__+": "+str(e)[:200]})
    return {"url":url,"captures":captures,"scans":scans}
