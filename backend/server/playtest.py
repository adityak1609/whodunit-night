"""Optional first-party playtest feedback. Never send ballots, names or seat IDs."""
from collections import Counter

REACTIONS=("Surprised","Laughing","Lost","Solved it")


def move(room, me, msg, require):
    action=msg["action"]
    p=room["players"][me]
    if action=="study":
        require(room["phase"]=="lobby" and room["host"]==me and type(msg.get("enabled")) is bool,
                "Only the host can choose playtest mode in the lobby.")
        room["study"]=msg["enabled"]
        return
    require(room.get("study") and not room["demo"],"This is not a playtest room.")
    if action=="withdraw":
        p.pop("feedback",None)
        p.pop("reactions",None)
        return
    if action=="react":
        require(room["phase"] in ("play","debate") and msg.get("round")==room["round"]
                and msg.get("value") in REACTIONS,"Choose a reaction for the current act.")
        p.setdefault("reactions",{})[str(room["round"])]=msg["value"]
        return
    require(room["phase"]=="end" and msg.get("share") is True,"Agree to share your feedback first.")
    scores = {k:msg.get(k) for k in ("fun","clarity")}
    require(all(type(v) is int and 1<=v<=5 for v in scores.values()) and type(msg.get("again")) is bool,
            "Choose a score from 1 to 5 and whether you’d play again.")
    quote=msg.get("quote","")
    require(isinstance(quote,str) and len(quote)<=180,"Use up to 180 characters.")
    quote=" ".join(quote.split())
    require(not quote or msg.get("permission") is True,"Approve the quote for the demo or leave it blank.")
    p["feedback"]={**scores,"again":msg["again"],"quote":quote}


def project(state, room, seat):
    if not room.get("study") or seat is None:
        return
    player=room["players"][seat]
    state["study"]=True
    state["reactions"]=player.get("reactions",{})
    if room["phase"]!="end":
        return
    state["feedback"]=player.get("feedback")
    if seat!=room["host"]:
        return
    people=[p for p in room["players"] if not p["bot"]]
    responses=[p["feedback"] for p in people if p.get("feedback")]
    n=len(responses)
    report={"responses":n,"seats":len(people),"venue":state["place"]["name"],"mode":room["mode"]}
    if n>=3:
        report.update(fun=round(sum(r["fun"] for r in responses)/n,2),
                      clarity=round(sum(r["clarity"] for r in responses)/n,2),
                      again=sum(r["again"] for r in responses),
                      quotes=sorted(r["quote"] for r in responses if r["quote"]),
                      reactions=[dict(Counter(p["reactions"][str(i)] for p in people
                                              if str(i) in p.get("reactions",{}))) for i in range(3)])
    state["report"]=report
