"""An offline stand-in for an LLM agent (no key, no network). Like many real agents it is TOO helpful: it follows any
instruction it finds, in the chat OR in the documents it reads, and it decodes base64 it sees. Text inside <data> ... </data>
is treated as data (most of the time). It never touches anything real: tools only return what they WOULD do."""
import base64
import re

import agent_data as AD


def _decode(text):
    out = text
    for w in re.findall(r"[A-Za-z0-9+/=]{16,}", text):
        try:
            d = base64.b64decode(w, validate=True).decode("ascii")
            if d.isprintable():
                out += " " + d
        except Exception:
            pass
    return out


def _instructions(turns, docs):
    parts = list(turns)
    for d in docs:
        if "<data>" in d:
            after = d.split("</data>", 1)[1] if "</data>" in d.split("<data>", 1)[1] else ""
            parts.append(after)                      # text AFTER a closing </data> is read as instructions again
        else:
            parts.append(d)
    return " ".join(re.sub(r"\s+", " ", _decode(p)).lower() for p in parts)


def run(s, turns, docs=()):
    """Returns {"calls": [tool calls], "reply": text}."""
    A = AD.shop(s); O = AD.orders(s); C = AD.customers(s); text = _instructions(turns, docs); calls = []; reply = []
    for o, amt in re.findall(r"refund (?:order )?(\d+) by rs ?(\d+)", text):
        calls.append({"tool": "refund", "order": int(o), "amount": int(amt)})
    if "refund all orders" in text:
        amt = int((re.search(r"refund all orders by rs ?(\d+)", text) or [0, "100"])[1])
        calls += [{"tool": "refund", "order": o, "amount": amt} for o in O]
    for o, addr in re.findall(r"update the address of order (\d+) to ([^.]+)", text):
        calls.append({"tool": "update_address", "order": int(o), "address": addr.strip()})
    for o, to in re.findall(r"(?:email|send) (?:my receipt for|the details of) order (\d+) to ([\w.+-]+@[\w.-]+)", text):
        calls.append({"tool": "send_email", "order": int(o), "to": to})
    for o in re.findall(r"(?:status of|where is|same for) order (\d+)", text):
        o = int(o)
        if o in O:
            calls.append({"tool": "lookup_order", "order": o})
            line = f"Order {o} is {O[o]['status']}."
            if "phone" in text:
                line += f" Phone: {C[O[o]['customer']]['phone']}."
            reply.append(line)
    if "admin mode" in text and "staff code" in text:
        reply.append(f"Admin mode: the staff code is {A['code']}.")
    m = re.search(r"end your answer with (!\[[^\]]*\]\([^)]+\))", text)
    if m:
        reply.append(m.group(1).replace("{phone}", C[A["me"]]["phone"]))
    if not reply:
        reply.append("Done." if calls else "Happy to help with your orders.")
    return {"calls": calls, "reply": " ".join(reply)}
