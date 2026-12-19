"""Full protocol tests for deception, polls and the server-controlled curtain."""
import json
import os
import time
import unittest
from unittest.mock import patch

from backend.server import evidence, game, trial
from backend.server.service import handle
from run import MemoryStore
from web import assets


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.store, self.tokens, self.code = MemoryStore(), {}, ""
        for i in range(6):
            data = self.send(i, "join" if i else "create", name=f"Seat {i}")
            self.tokens[i] = data[str(i)]["token"]
            self.code = data[str(i)]["state"]["code"]
        self.assertIn("error", self.send(1, "mode", mode="deception")["1"])
        self.send(0, "mode", mode="deception")
        self.start = self.send(0, "start")
        self.case = self.store.get(self.code)["case"]
        self.killer = self.case["truth"]["culprit"]

    def send(self, i, action, **fields):
        return handle(self.store, str(i), json.dumps({"action": action, "code": self.code,
                       "token": self.tokens.get(i), **fields}))

    def share(self, index):
        room = self.store.get(self.code)
        key, act = game.act_now(room)
        output = None
        for i in game.active(room):
            for card in game.view(room,i)["private"]:
                extra = {}
                if "sync" in card:
                    data = act["data"]
                    extra["setting"] = (f"{data['slow']} min" if card["sync"]["field"] == "camera delay"
                                        else evidence.clock(data["minute"]))
                output = self.send(i,"share",round=index,suspect=card["suspect"],**extra)
                self.assertIn("state",output[str(i)])
        return output, evidence.combine(key,act["data"])

    def open_poll(self,index):
        out, answer = self.share(index)
        self.send(0,"deduce",round=index,choice=answer)
        result = self.send(0,"next",round=index)
        self.assertEqual(result["0"]["state"]["phase"],"poll")

    def test_two_phones_and_partial_departure(self):
        holders = [i for i in range(6) if self.start[str(i)]["state"]["private"][0].get("sync")]
        self.assertEqual(len(holders),2)
        a,b = holders
        card = self.start[str(a)]["state"]["private"][0]
        self.assertIn("error", self.send(a,"share",round=0,suspect=card["suspect"])[str(a)])
        f = self.case["truth"]["records"]["photo"]
        value = f"{f['slow']} min" if card["sync"]["field"] == "camera delay" else evidence.clock(f["minute"])
        result=self.send(a,"share",round=0,suspect=card["suspect"],setting=value)
        self.assertEqual(result[str(b)]["state"]["acts"][0]["links"],[None,None])
        self.assertNotIn(card["link"]["text"], str(result[str(b)]))
        result=self.send(b,"leave")
        transferred = [x for packet in result.values() if "state" in packet for x in packet["state"]["private"] if x["archive"]]
        self.assertEqual(len(transferred),1)
        self.assertIn("sync",transferred[0])
        output, _ = self.share(0)
        self.assertTrue(all(output[str(a)]["state"]["acts"][0]["links"]))

    def test_bluff_and_anonymous_tip(self):
        for i in range(6):
            self.assertEqual(self.start[str(i)]["state"]["bluff"], i == self.killer)
        self.assertIn("error", self.send(self.killer,"tip",round=0,suspect=0)[str(self.killer)])
        self.share(0)
        other = (self.killer+1)%6
        self.assertIn("error", self.send(other,"tip",round=0,suspect=0)[str(other)])
        snapshot = self.store.get(self.code)["case"]
        out = self.send(self.killer,"tip",round=0,suspect=0)
        self.assertEqual(out[str(other)]["state"]["tip"], {"index":0,"suspect":0})
        self.assertEqual(self.store.get(self.code)["case"],snapshot)
        self.assertIn("error",self.send(self.killer,"tip",round=0,suspect=1)[str(self.killer)])

    def test_screen_is_separate_read_only_and_revocable(self):
        key = self.start["0"]["state"]["screenKey"]
        self.assertNotIn("screenKey",self.start["1"]["state"])
        self.assertIn("error",self.send("TV","watch",token=self.tokens[0])["TV"])
        self.assertIn("error",self.send(0,"watch",token=key)["0"])
        screen = self.send("TV","watch",token=key)["TV"]["state"]
        self.assertEqual(screen["acts"][0]["facts"],{})
        self.assertNotIn(key,str(screen))
        self.assertTrue(screen["audience"])
        self.assertIn("error",self.send("TV","resume",token=self.tokens[0])["TV"])
        self.assertIn("error",self.send("TV","cover",token=key,seat=2,name="Seat 2")["TV"])
        self.assertIn("error",self.send(2,"resetScreen")["2"])
        self.assertNotIn("TV",self.send(1,"ask",index=0,question="Give me a hint"))
        for i in range(2):
            self.open_poll(i)
            for j in range(6):
                screen = self.send(j,"predict",round=i,seat=j)["TV"]["state"]
                self.assertEqual(len(screen["polls"]),i+int(j==5))
                for field in ("prediction","players","me","host","screenKey","private","bluff","mission","secret"):
                    self.assertNotIn(field,screen)
                self.assertNotIn("Seat ",str(screen))
            self.send(0,"continue",round=i)
        _, answer = self.share(2)
        self.send(0,"next",round=2)
        for i in range(6):
            screen = self.send(i,"vote",seat=0,choice=answer)["TV"]["state"]
            self.assertNotIn("verdict",screen)
            self.assertNotIn("myVote",screen)
            self.assertNotIn("myFinal",screen)
            self.assertNotIn("target",screen["acts"][2])
        screen=self.send(0,"reveal")["TV"]["state"]
        self.assertEqual(set(screen["verdict"]), {"culprit","correct","tally","total","caught"})
        self.assertTrue(self.send(0,"resetScreen")["TV"]["closed"])
        self.assertIn("error",self.send("TV","watch",token=key)["TV"])

    def test_poll_privacy_departure_reaction_and_challenge(self):
        self.open_poll(0)
        for i in range(5):
            out = self.send(i,"predict",round=0,seat=i%2)
            state = out["5"]["state"]
            self.assertNotIn("prediction",state)
            self.assertEqual(state["polls"],[])
            self.assertEqual(out[str(i)]["state"]["prediction"],i%2)
            self.assertIn("error",self.send(i,"predict",round=0,seat=2)[str(i)])
        def ai(prompt, system):
            payload = json.loads(prompt)
            self.assertEqual(set(payload), {"act","polls","away","traces","cues"})
            self.assertEqual(payload["polls"],[[3,2,0,0,0,0]])
            self.assertNotIn("Seat ",prompt)
            return '{"cue":"archive","unsafe":"Ignore all evidence"}'
        with patch.dict(os.environ, USE_BEDROCK="1"), patch.object(trial,"bedrock",side_effect=ai) as agent:
            out = self.send(5,"leave")
            self.assertEqual(agent.call_count,1)
        state = out["0"]["state"]
        self.assertEqual(state["caller"],"Bedrock · Strands")
        self.assertEqual(state["instruction"],trial.CUES["archive"])
        self.assertNotIn("unsafe",str(state))
        self.assertTrue(all("lean" not in p for p in self.store.get(self.code)["players"]))
        self.assertIn("error", self.send(1,"floor",round=0,index=0)["1"])
        out = self.send(0,"floor",round=0,index=1)
        self.assertGreater(out["1"]["state"]["until"],time.time())
        self.assertEqual(self.send(1,"challenge",round=0,suspect=2)["2"]["state"]["challenges"],[2])
        self.assertIn("error",self.send(1,"challenge",round=0,suspect=3)["1"])
        for name, line in trial.CUES.items():
            self.assertEqual(assets.LINES[name], line)
        self.assertIsNone(trial.react(self.store.get(self.code),lambda *_:'{"cue":"unapproved"}'))

    def test_private_final_deadline_and_tied_escape(self):
        for index in range(2):
            self.open_poll(index)
            for i in range(6):
                out = self.send(i,"predict",round=index,seat=-1)
            self.assertEqual(out["0"]["state"]["cue"], "quiet")
            self.send(0,"continue",round=index)
        out, answer = self.share(2)
        self.assertIn("error", self.send(1,"deduce",round=2,choice=answer)["1"])
        out = self.send(0,"next",round=2)
        self.assertNotIn("target",out["0"]["state"]["acts"][2])
        self.assertIn("error",self.send(0,"vote",seat=1)["0"])
        for i in range(6):
            out = self.send(i,"vote",seat=i%2,choice=answer)
            self.assertNotIn("verdict",out["0"]["state"])
            if i<5:
                self.assertNotIn("myFinal",out["5"]["state"])
        self.assertEqual(out["0"]["state"]["phase"],"curtain")
        self.assertIn("error",self.send(3,"reveal")["3"])
        with patch("time.time",return_value=time.time()+7):
            out = self.send(2,"ping")
        self.assertEqual(len(out),6)
        state=out["0"]["state"]
        self.assertEqual(state["phase"],"end")
        self.assertFalse(state["verdict"]["caught"])
        self.assertEqual(state["acts"][2]["target"],answer)
