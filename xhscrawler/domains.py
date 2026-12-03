"""Domain presets and thin adapters for existing discovery infrastructure."""
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from .discovery import discover, clean_url, period
from .provider import ProviderError, BudgetExceeded

SPOT="creator/fetch_creator_hot_spot_billboard"
MUSIC="creator/fetch_creator_hot_music_billboard"
CHALLENGE="creator/fetch_creator_hot_challenge_billboard"
MEME_TAGS="1004,1000,1002,1003,1001"
GAME_TAGS="12000,12001"
DOMAINS={
    "general":{"name":"通用热点","platforms":None,"boards":[],
               "demo":["AI智能眼镜","冬季旅游","AI办公工具"],"focus":""},
    "memes":{"name":"网络热梗","platforms":["douyin","bilibili-hot-search","bilibili-hot-video","bilibili-ranking","weibo","tieba"],
             "boards":[("玩法总榜",SPOT,{"billboard_tag":MEME_TAGS,"hot_search_type":1}),
                       ("玩法上升榜",SPOT,{"billboard_tag":MEME_TAGS,"hot_search_type":3}),
                       ("热门音乐",MUSIC,{"billboard_tag":"0","order_key":4,"time_filter":2}),
                       ("热门挑战",CHALLENGE,{})],
             "demo":["演示流行语","演示二创玩法","演示热门音乐"],
             "focus":"分析梗的含义、使用场景、二创形式、传播线索和文化语境。首次观察不等于起源；没有视频画面、音频或传播证据时明确未知。"},
    "gaming":{"name":"游戏热点","platforms":["douyin","bilibili-hot-search","bilibili-hot-video","bilibili-ranking","steam","weibo"],
              "boards":[("游戏总榜",SPOT,{"billboard_tag":GAME_TAGS,"hot_search_type":1}),
                        ("游戏上升榜",SPOT,{"billboard_tag":GAME_TAGS,"hot_search_type":3})],
              "demo":["演示新游上线","演示版本更新","演示玩法讨论"],
              "focus":"识别游戏、版本、角色、玩法、玩家期待、争议和消费需求；区分玩家意见、热榜信号与真实市场指标，不推断销量或整体玩家态度。"}
}

def preset(domain):
    if domain not in DOMAINS:
        raise ValueError("Unknown monitoring domain")
    return DOMAINS[domain]

def identity(title):
    return unicodedata.normalize("NFKC",title).strip().casefold()

def board_rows(payload):
    """Only accept named ranking lists; undocumented shapes fail visibly."""
    if not isinstance(payload,dict) or payload.get("status_code") not in (None,0):
        raise ProviderError("Board upstream error")
    known=("list","items","data_list","hot_list","hot_spot_list","billboard_list","rank_list",
           "music_list","challenge_list","word_list","spot_list")
    queue=[(payload,0)]
    for node,depth in queue:
        if depth>3:
            continue
        for key in known:
            entries=node.get(key)
            if not isinstance(entries,list):
                continue
            if not entries:
                return []
            out=[]
            for idx,item in enumerate(entries,1):
                if not isinstance(item,dict):
                    continue
                title=next((item[k] for k in ("word","title","name","hot_word","keyword","music_name","challenge_name","sentence")
                            if isinstance(item.get(k),str) and 0<len(item[k].strip())<=120),None)
                if title:
                    out.append({"keyword":title.strip(),"title":title.strip(),"platforms":["抖音"],
                                "best_rank":item.get("rank") if isinstance(item.get("rank"),int) else idx,
                                "url":clean_url(item.get("url"))})
            if out:
                return out
        for key in ("data","result","billboard","rank_data"):
            if isinstance(node.get(key),dict):
                queue.append((node[key],depth+1))
    raise ProviderError("Unsupported board response shape; live mapping requires validation")

def fetch_boards(provider,domain):
    result={"candidates":[],"boards":[],"unavailable":[]}
    for label,endpoint,params in preset(domain)["boards"]:
        before=provider.calls
        try:
            items=board_rows(provider.get(endpoint,params))
            result["boards"].append({"name":label,"count":len(items),"calls":provider.calls-before})
            for item in items[:max(1,24//len(preset(domain)["boards"]))]:
                result["candidates"].append({**item,"board":label,"candidate_source":"tikhub_board"})
        except ProviderError as exc:
            result["unavailable"].append(label+": "+str(exc))
            result["boards"].append({"name":label,"count":None,"calls":provider.calls-before})
            if isinstance(exc,BudgetExceeded):
                break
    return result

def merge_candidates(*groups,limit=40):
    out={}
    for group in groups:
        for raw in group:
            title=raw.get("keyword")
            if not isinstance(title,str) or not 0<len(title.strip())<=120:
                continue
            key=identity(title)
            evidence={k:raw[k] for k in ("candidate_source","board","platforms","best_rank","dates","url") if k in raw}
            if key not in out:
                out[key]={**raw,"keyword":title.strip(),"signals":[]}
            out[key]["signals"].append(evidence)
    return list(out.values())[:limit]

def domain_discovery(domain,days=7,provider=None,client=None,data_dir=None):
    config=preset(domain)
    if domain=="general":
        return discover(days,10,**({"client":client} if client else {}))
    try:
        found=discover(days,40,platforms=config["platforms"],**({"client":client} if client else {}))
    except Exception:
        found={"period":period(days),"missing_dates":None,"latest":[],"daily_keywords":[],
               "summary":"","candidates":[],"unavailable":["TrendRadar unavailable"]}
    boards=fetch_boards(provider,domain) if provider is not None else {"candidates":[],"boards":[],"unavailable":[]}
    trend=[{**c,"candidate_source":"trendradar"} for c in found["candidates"]]
    # Reserve room for both sources rather than letting a single board crowd out all others.
    found["candidates"]=merge_candidates(boards["candidates"][:24],trend[:16])
    found["daily_keywords"]=[]  # upstream keyword tool is not platform-scoped
    found["summary"]=""  # upstream summary tool is not platform-scoped
    found["domain"]=domain
    found["boards"]=boards["boards"]
    found["unavailable"]+=boards["unavailable"]
    found["board_calls"]=sum(x["calls"] for x in boards["boards"])
    found["observed_at"]=datetime.now(timezone.utc).isoformat()
    if data_dir is not None:
        from .weekly import save_report
        folder=Path(data_dir)/"discovery"/domain
        folder.mkdir(parents=True,exist_ok=True)
        save_report(folder/(uuid4().hex+".json"),found)
    return found

def board_topics(found,limit=3):
    return [r["keyword"] for r in found["candidates"]
            if any(s.get("candidate_source")=="tikhub_board" for s in r.get("signals",[]))][:limit]
