"""Shared room searches, private character actions and consensual side stories."""
import secrets
import time

from .evidence import SCENES, combine, matches
from .mystery import character
from .venues import VENUES

# A different object puzzle in each physical room. Never use a person's
# unrevealed observation or identity as a combination.
LOCKS = {
    "photo": ("Desk bell", "Strike the bell once per hand on the clock, ignoring seconds.", ["1","2","3"], "2"),
    "mask": ("Mirror safe","A reflection shows the code 731 from left to right. Reverse the order.",["137","317","713"],"137"),
    "key": ("Bookcase","Pull the volume exactly between IX and XIII.",["X","XI","XII"],"XI"),
    "signal": ("Switchboard","The switch repeats short, long, long. What is the seventh pulse?",["Short","Long","Silence"],"Short"),
    "chime": ("Menu","The chef serves pears after soup and before cake. What is second?",["Soup","Cake","Pears"],"Pears"),
    "cargo": ("Lost luggage","Tags count down by sevens. 42, 35, 28, …",["14","21","24"],"21"),
    "tread": ("Boot rack","Three pairs went out. Four boots returned. How many boots are missing?",["1","2","3"],"2"),
    "wax": ("Mantel","Three candles burn. You extinguish two. When the lit one melts away, how many remain?",["1","2","3"],"2"),
    "lift": ("Cable wheel","A pointer at north turns clockwise by three quarter-turns. Where does it land?",["East","South","West"],"West"),
}
POWERS = [
    ("Duet","Keep two plausible answers to an open puzzle, including the right one.","duet"),
    ("Sleight of hand","Eliminate one impossible answer to an open puzzle.","trick"),
    ("Trace count","Count the published observations compatible with each possible answer.","count"),
    ("Borrowed time","Add 20 seconds to the current defence during a debate.","time"),
    ("Contact sheet","Group the current observations by matching details. Flag damaged records.","photo"),
    ("Second helping","Give your connection an extra use of their ability.","gift"),
    ("Floor plan","Reveal every unsearched room’s puzzle to the whole group.","plan"),
    ("Head start","Open the first locked room for the group without solving its puzzle.","sprint"),
    ("Shortlist","List the suspects still possible after the solved acts.","list"),
    ("Guest book","Identify a guest cleared by a solved act and show the reason.","clear"),
    ("Authentication","Find the closest near misses across all solved acts.","near"),
]
RUMOURS = [
    "swapped Vale’s auction slips to save an old recording",
    "forged a backstage pass for the midnight performance",
    "hid a rare orchid in the luggage of a rival bidder",
    "sold a counterfeit clock at last winter’s ball",
    "staged a photograph to embarrass Vale",
    "smuggled the original recipe book out of Vale’s safe",
    "copied the plans to Vale’s private suite",
    "rigged a charity ski race to win a wager",
    "sold a chapter of Vale’s diary to a newspaper",
    "rented an empty suite to an anonymous bidder",
    "passed off a reproduction as a lost masterpiece",
]


def setup(room):
    seats = list(range(len(room["players"])))
    secrets.SystemRandom().shuffle(seats)
    room["bonds"] = {}
    room["map"] = [{"status":"hidden"} for _ in range(3)]
    for i, other in zip(seats,seats[1:]+seats[:1]):
        room["bonds"][str(i)] = {"to":other,"status":"new"}
        room["players"][i].update(energy=1,used=[],finds=0)


def depart(room, seat):
    for sender, bond in room["bonds"].items():
        if seat in (int(sender),bond["to"]) and bond["status"] in ("new","offered"):
            bond["status"]="closed"


def resolve(room, sender, choice):
    bond = room["bonds"][str(sender)]
    bond["status"] = choice
    room["players"][bond["to"]]["energy"] += 1 if choice=="kept" else 2
    if choice=="kept":
        room["players"][sender]["energy"]+=1


def description(room, sender):
    other = room["bonds"][str(sender)]["to"]
    case = room["case"]
    return (f"{character(case,sender)[0]} and {character(case,other)[0]} "
            + RUMOURS[case["truth"]["cast"][sender]]+".")


def unlock(room, index, player, bonus=True):
    slot = room["map"][index]
    slot.update(status="open")
    player["finds"]+=1
    if bonus:
        player["energy"]+=1


def eligible(room, op):
    key=room["case"]["plan"][room["round"]]["trace"]
    act=room["case"]["acts"][key]
    phase=room["phase"]
    ready=all(c.get("shared") for c in act["cards"] if c["link"] is not None)
    if op in ("duet","trick"):
        return ready and not act.get("closed") and phase=="play"
    if op=="time":
        return phase=="debate" and bool(room["polls"][-1]["leaders"])
    if op in ("list","clear","near"):
        return any(a.get("closed") for a in room["case"]["acts"].values())
    if op=="plan":
        return any(m["status"]=="hidden" for m in room["map"])
    if op=="sprint":
        return any(m["status"]!="open" for m in room["map"])
    if op in ("photo","count"):
        return any(c.get("shared") for c in act["cards"])
    return True


def power(room, me, op):
    key=room["case"]["plan"][room["round"]]["trace"]
    case=room["case"]
    act=case["acts"][key]
    choices=SCENES[key]["choices"]
    if op in ("duet","trick"):
        right=combine(key,act["data"])
        wrong=secrets.choice([v for v in choices if v!=right])
        if op=="duet":
            return "One of these is correct · "+" or ".join(sorted([right,wrong]))
        return f"Rule out {wrong} for this question."
    if op=="count":
        def count(v):
            return sum(bool(c.get("shared")) and any(matches(key,x,v) for x in c["allowed"]) for c in act["cards"])
        return "Guests who would still fit each answer · "+" · ".join(f"{v} ({count(v)})" for v in choices)
    if op=="time":
        room["until"]=max(room["until"],time.time())+20
        return "The current speaker has 20 extra seconds."
    if op=="gift":
        room["players"][room["bonds"][str(me)]["to"]]["energy"]+=1
        return "Your connection gained an extra ability use."
    if op=="plan":
        for slot in room["map"]:
            if slot["status"]=="hidden":
                slot["status"]="found"
        return "Every room is mapped. Open the map to solve the remaining locks."
    if op=="sprint":
        idx=next(i for i,m in enumerate(room["map"]) if m["status"]!="open")
        unlock(room,idx,room["players"][me],False)
        return "Opened the "+VENUES[room["venue"]]["rooms"][idx]+" for everyone."
    if op=="photo":
        groups={}
        for c in act["cards"]:
            if c.get("shared"):
                label="Archive" if c.get("archive") else c["allowed"][0].split()[-1] if key=="photo" else c["allowed"][0]
                groups.setdefault(label,[]).append(character(case,c["suspect"])[0])
        return " · ".join(k+" — "+", ".join(sorted(v)) for k,v in sorted(groups.items()))
    # Treat missing observations as unknown. Never test the secret ledger.
    ruled={character(case,i)[0]:[] for i in range(len(room["players"]))}
    for k,a in case["acts"].items():
        if a.get("closed"):
            for card in a["cards"]:
                if card.get("shared") and not any(matches(k,x,combine(k,a["data"])) for x in card["allowed"]):
                    ruled[character(case,card["suspect"])[0]].append(SCENES[k]["unit"])
    if op=="list":
        return "Still possible · "+", ".join(sorted(n for n,v in ruled.items() if not v))
    if op=="clear":
        cleared=[n for n,v in ruled.items() if v]
        if not cleared:
            return "No published observation has cleared a guest yet."
        name=secrets.choice(cleared)
        return name+" is cleared by "+", ".join(ruled[name])+"."
    return "Failing exactly one test · "+(", ".join(sorted(n for n,v in ruled.items() if len(v)==1)) or "None yet")


def move(room, me, msg, require):
    require(room["phase"] in ("play","debate") and msg.get("round")==room["round"],"The investigation has moved on.")
    player=room["players"][me]
    action=msg["action"]
    bond=room["bonds"][str(me)]
    if action in ("inspect","unlock"):
        i=msg.get("room")
        require(type(i) is int and 0<=i<3,"Select a room.")
        slot=room["map"][i]
        if action=="inspect":
            require(slot["status"]=="hidden","Another guest already searched here.")
            slot["status"]="found"
        else:
            require(slot["status"]=="found","This lock is no longer available.")
            key=VENUES[room["venue"]]["axes"][i]
            require(msg.get("answer")==LOCKS[key][3],"That didn’t open the lock. Read the clue again.")
            unlock(room,i,player)
    elif action=="offer":
        require(bond["status"]=="new","This invitation is no longer available.")
        bond["status"]="offered"
        if room["players"][bond["to"]]["bot"]:
            resolve(room,me,secrets.choice(["kept","exposed"]))
    elif action=="answerPact":
        sender=next(int(k) for k,b in room["bonds"].items() if b["to"]==me)
        require(room["bonds"][str(sender)]["status"]=="offered" and msg.get("choice") in ("kept","exposed"),
                "No open pact.")
        resolve(room,sender,msg["choice"])
    elif action=="ability":
        op=POWERS[room["case"]["truth"]["cast"][me]][2]
        require(player["energy"]>0 and room["round"] not in player["used"],"Ability already spent.")
        require(eligible(room,op) and (op!="gift" or not room["players"][bond["to"]]["away"]),
                "The conditions for this ability haven’t been met.")
        result=power(room,me,op)
        player["energy"]-=1
        player["used"].append(room["round"])
        player.setdefault("notes",[]).append({"act":room["round"],"text":result})


def project(state, room, seat):
    venue=VENUES[room["venue"]]
    state["map"]=[]
    for i,slot in enumerate(room["map"]):
        key=venue["axes"][i]
        obj,question,options,_=LOCKS[key]
        item={"status":slot["status"],"object":obj}
        if slot["status"]=="found":
            item.update(question=question,choices=options)
        if slot["status"]=="open":
            item.update(fragment=venue["archive"][i],hint=SCENES[key]["hint"],title=SCENES[key]["title"])
        state["map"].append(item)
    state["rumours"]=[description(room,int(i)) for i,b in room["bonds"].items() if b["status"]=="exposed"]
    if seat is None:
        return
    player=room["players"][seat]
    bond=room["bonds"][str(seat)]
    name,effect,op=POWERS[room["case"]["truth"]["cast"][seat]]
    ready=(player["energy"]>0 and room["round"] not in player["used"] and eligible(room,op)
           and (op!="gift" or not room["players"][bond["to"]]["away"]))
    state["talent"]={"name":name,"effect":effect,"energy":player["energy"],"ready":ready,
                     "used":room["round"] in player["used"],"notes":player.get("notes",[])}
    state["bond"]={"status":bond["status"]}
    if bond["status"]!="closed":
        state["bond"].update(name=character(room["case"],bond["to"])[0],story=description(room,seat))
    for i,b in room["bonds"].items():
        if b["to"]==seat and b["status"] in ("offered","kept","exposed"):
            state["invitation"]={"status":b["status"],"story":description(room,int(i))}
