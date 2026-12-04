"""Unpack the CLI's --output-format json result: write the reply text, log and print the token usage only."""
import json, re, sys

raw, out, log, name = sys.argv[1:5]
r = json.load(open(raw))
text = r.get("result") or ""
m = re.match(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", text, re.S)   # tolerate a code fence
open(out, "w").write(m.group(1) if m else text)
u = r.get("usage") or {}
rec = dict(request=name, is_error=r.get("is_error"), turns=r.get("num_turns"),
           input=u.get("input_tokens", 0), cache_write=u.get("cache_creation_input_tokens", 0),
           cache_read=u.get("cache_read_input_tokens", 0), output=u.get("output_tokens", 0),
           models=sorted((r.get("modelUsage") or {}).keys()))
rec["total"] = rec["input"] + rec["cache_write"] + rec["cache_read"] + rec["output"]
open(log, "a").write(json.dumps(rec) + "\n")
print(json.dumps(rec))
