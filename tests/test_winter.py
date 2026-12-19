import json
import random
import unittest
from copy import deepcopy
from backend.server import director, game, mystery, witness
from backend.server.evidence import combine, SCENES
from backend.server.explore import LOCKS
from backend.server.service import handle
from run import MemoryStore


class WinterTests(unittest.TestCase):
    def test_cases_and_departures(self):
        rng=random.Random(41)
        for venue in ("express","lodge"):
            for count in range(4,12):
                for _ in range(25):
                    case=mystery.derive(mystery.make_truth(count,rng,venue),rng)
                    mystery.verify(case)
                    for key,act in case["acts"].items():
                        self.assertIn(combine(key,act["data"]),SCENES[key]["choices"])
                    for seat in range(count):
                        copy=deepcopy(case)
                        mystery.reseal(copy,seat,[i for i in range(count) if i!=seat])
                        self.assertEqual(mystery.solve(count,copy["acts"].values()),{case["truth"]["culprit"]})

    def party(self,venue):
        room=game.create("WINTER",False)
        for i in range(6):
            game.join(room,{"name":f"Guest {i}"},str(i))
        self.room=room
        self.act(0,"venue",venue=venue)
        self.act(0,"study",enabled=True)
        self.act(0,"start")
        return room

    def act(self,i,action,**args):
        game.apply(self.room,i,dict(action=action,round=self.room.get("round"),**args),director.local_case)

    def test_map_pacts_and_reactions(self):
        r=self.party("lodge")
        hidden=game.view(r)
        self.assertNotIn("bond",hidden)
        self.assertNotIn("talent",hidden)
        self.assertNotIn("fragment",hidden["map"][0])
        self.act(0,"inspect",room=0)
        with self.assertRaises(game.GameError):
            self.act(0,"unlock",room=0,answer="x")
        self.act(1,"unlock",room=0,answer=LOCKS["tread"][3])
        self.assertIn("fragment",game.view(r)["map"][0])
        self.assertEqual(game.view(r,1)["talent"]["energy"],2)
        self.act(0,"offer")
        other=r["bonds"]["0"]["to"]
        self.assertEqual(game.view(r,other)["invitation"]["status"],"offered")
        self.assertFalse(game.view(r)["rumours"])
        self.act(other,"answerPact",choice="exposed")
        self.assertEqual(len(game.view(r)["rumours"]),1)
        self.assertNotIn(game.view(r,0)["secret"],str(game.view(r)))
        self.act(2,"offer")
        game.depart(r,r["bonds"]["2"]["to"])
        self.assertEqual(r["bonds"]["2"]["status"],"closed")
        with self.assertRaises(game.GameError):
            self.act(2,"offer")

    def test_ability_privacy_and_followups(self):
        seen=set()
        for _ in range(40):
            r=self.party("express")
            key,a=game.act_now(r)
            for c in a["cards"]:
                c["shared"]=True
            for i,cast in enumerate(r["case"]["truth"]["cast"]):
                a["closed"]=cast in (8,9,10)
                if cast==3:
                    r.update(phase="debate",until=0,polls=[{"leaders":[0],"cue":"alibi","source":"House script","tally":[1],"count":1}],floor=0,challenges=[])
                self.act(i,"ability")
                self.assertNotIn("notes",game.view(r))
                with self.assertRaises(game.GameError):
                    self.act(i,"ability")
                seen.add(cast)
                r.update(phase="play",polls=[])
            st=game.view(r,1)
            ans=witness.interview(st,0,None,"Tell me more",previous=["record0","unknown"])
            self.assertIn("record1",ans["refs"])
            self.assertNotIn("unknown",str(ans))
            if len(seen)==11:
                break
        self.assertEqual(len(seen),11)

    def test_voluntary_report(self):
        room=self.party("express")
        self.act(1,"react",value="Surprised")
        self.assertNotIn("reactions",game.view(room))
        for index in range(3):
            key,a=game.act_now(room)
            for card in a["cards"]:
                card["shared"]=True
            answer=combine(key,a["data"])
            if index<2:
                self.act(0,"deduce",choice=answer)
            self.act(0,"next")
            if index<2:
                for i in range(6):
                    self.act(i,"predict",seat=-1)
                self.act(0,"continue")
        for i in range(6):
            self.act(i,"vote",seat=0,choice=answer)
        self.act(0,"reveal")
        fields=dict(fun=4,clarity=5,again=True,quote="Great!",share=True)
        with self.assertRaises(game.GameError):
            self.act(1,"feedback",**fields)
        for i in (1,2,3):
            self.assertNotIn("quotes",game.view(room,0)["report"])
            self.act(i,"feedback",permission=True,**fields)
        report=game.view(room,0)["report"]
        self.assertEqual(report["responses"],3)
        self.assertEqual(report["reactions"][0],{"Surprised":1})
        self.assertNotIn("Guest",str(report))
        self.assertNotIn("report",game.view(room,3))
        self.assertNotIn("Great!",str(game.view(room)))
        self.act(1,"withdraw")
        self.assertNotIn("quotes",game.view(room,0)["report"])

    def test_demo_routing(self):
        for key in ("express","lodge"):
            state=handle(MemoryStore(),"human",json.dumps(dict(action="demo",venue=key)))["human"]["state"]
            self.assertEqual(state["venue"],key)
            self.assertEqual(len(state["map"]),3)
