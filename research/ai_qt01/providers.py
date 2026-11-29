"""Connectivity adapters. Disabled unless free allowance is independently verified.
Never log credentials or automatically retry billable requests.
"""
import os, json, urllib.request, urllib.error, re

def probe(provider, model, approved_free=False):
    if approved_free is not True:
        return {"status":"blocked","reason":"free allowance not verified"}
    if not re.fullmatch(r"[A-Za-z0-9_./@-]+",model):
        raise ValueError("invalid model")
    headers={"Content-Type":"application/json"}
    prompt="Reply OK"
    if provider=="groq":
        key=os.environ["GROQ_API_KEY"]
        url="https://api.groq.com/openai/v1/chat/completions"
        headers["Authorization"]="Bearer "+key
        body={"model":model,"messages":[{"role":"user","content":prompt}],"max_tokens":8}
    elif provider=="cloudflare":
        account=os.environ["CLOUDFLARE_ACCOUNT_ID"]
        if not re.fullmatch(r"[a-fA-F0-9]{32}",account):
            raise ValueError("invalid account ID")
        url=f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{model}"
        headers["Authorization"]="Bearer "+os.environ["CLOUDFLARE_API_TOKEN"]
        body={"messages":[{"role":"user","content":prompt}],"max_tokens":8}
    elif provider in ("gemini","gemma"):
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers["x-goog-api-key"]=os.environ["GEMINI_API_KEY"]
        body={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"maxOutputTokens":8}}
    else:
        raise ValueError("unsupported provider")
    req=urllib.request.Request(url,data=json.dumps(body).encode(),headers=headers,method="POST")
    try:
        with urllib.request.urlopen(req,timeout=20) as response:
            data=json.load(response)
            if provider == "cloudflare":
                result = data.get("result") if isinstance(data, dict) else None
                reply = result.get("response") if isinstance(result, dict) else None
                if not (isinstance(reply, str) and reply.strip() and data.get("success") is True):
                    return {"status": "invalid_response", "http": response.status, "provider": provider, "api_error": True}
            return {"status":"response_received","http":response.status,"provider":provider,"model":model,"api_error":bool(data.get("error") or data.get("success") is False)}
    except urllib.error.HTTPError as exc:
        return {"status":"http_error","http":exc.code,"provider":provider}
    except (OSError,ValueError):
        return {"status":"connection_or_response_error","provider":provider}
if __name__=="__main__":
    assert probe("groq","test")["status"]=="blocked"
    print("offline safety gate passed")
