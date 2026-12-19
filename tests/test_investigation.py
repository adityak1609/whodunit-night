"""Case consistency, privacy and social features specific to the three new deductions."""

from copy import deepcopy
from io import BytesIO
import json
import os
import time
import unittest
from unittest.mock import patch

from backend.server import director, game, mystery, evidence, witness
from backend.server.service import handle
from run import MemoryStore
from web import assets


class InvestigationTests(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()
        packet = handle(self.store, "ws", '{"action":"demo"}')["ws"]
        self.state = packet["state"]
        self.auth = {"code": self.state["code"], "token": packet["token"]}

    def move(self, action, **extra):
        result = handle(self.store, "ws", json.dumps(dict(self.auth, action=action, **extra)))
        self.assertEqual(set(result), {"ws"})
        if "state" in result["ws"]:
            self.state = result["ws"]["state"]
        return result["ws"]

    def test_traces_require_both_links_and_agree_with_replay(self):
        case = self.store.get(self.auth["code"])["case"]
        self.assertNotIn("target", self.state["acts"][0])
        self.assertNotIn("excluded", self.state["acts"][0])
        for act in case["acts"].values():
            for link in (0, 1):
                partial = deepcopy(act)
                partial["cards"] = [c for c in partial["cards"] if c["link"] != link]
                self.assertEqual(len(mystery.solve(10, [partial])), 10)
        self.assertIn("error", self.move("deduce", round=0, choice="Fox"))
        for i in range(3):
            self.move("share", round=i, suspect=self.state["private"][0]["suspect"])
            act = self.state["acts"][i]
            self.assertTrue(all(act["links"]))
            self.assertIn("error", self.move("deduce", round=i, choice="unverified"))
            answer = evidence.combine(act["key"], case["acts"][act["key"]]["data"])
            if i < 2:
                self.move("deduce", round=i, choice=answer)
            self.move("next", round=i)
            if i < 2:
                self.move("predict", round=i, seat=0)
                self.move("continue", round=i)
        self.assertIn("error", self.move("vote", seat=0, awards={game.AWARDS[0]: 0}))
        self.move("vote", seat=0, choice=answer, awards={game.AWARDS[0]: 2})
        self.move("reveal")
        self.assertEqual(self.state["honours"][1]["winners"], [2])
        remaining = set(range(10))
        for act in self.state["acts"]:
            remaining -= set(act["excluded"])
        self.assertEqual(remaining, {self.state["verdict"]["culprit"]})

    def test_witness_is_blind_to_unpublished_information(self):
        def agent(prompt, system, records):
            self.prompt = json.loads(prompt)
            self.records = records
            return '{"opening":1,"say":["scene","hint"],"text":"unsafe"}'
        with patch.dict(os.environ, {"USE_BEDROCK":"1"}), patch.object(witness,"bedrock",agent):
            reply = self.move("ask", index=0, question="What did you see?")
        self.assertEqual(set(self.prompt["catalogue"]), {"scene","hint"})
        self.assertEqual(set(self.records), {"scene","hint"})
        self.assertEqual(reply["reply"]["mode"],"Bedrock · Strands")
        self.assertNotIn("unsafe", str(reply))
        self.assertNotIn(self.state["secret"], str(self.prompt))
        self.assertNotIn(self.state["private"][0]["text"], str(self.prompt))
        self.assertNotIn("state", reply)
        self.assertIn("error", self.move("ask",index=2,question="Later?"))
        self.assertIn("error", self.move("ask",index=0,standin=1,question="Hello"))
        self.assertIn("error", self.move("ask",index=0,question="a"*181))
        response = witness.interview(self.state, 0, None, "Who is guilty?",
                                     lambda *_: '{"opening":0,"say":["solution","guest1"]}')
        self.assertIn("can’t confirm", response["text"])
        self.assertEqual(response["mode"], "House script")

    def test_understudy_only_uses_announced_identity(self):
        room = self.store.get(self.auth["code"])
        game.apply(room, 2, {"action":"introduce"}, director.local_case)
        for seat in [1,2]:
            game.depart(room,seat)
        state = game.view(room,0)
        self.assertEqual(witness.identity(state,0,1)[0], "Hotel archivist")
        self.assertEqual(witness.identity(state,0,2)[0], mystery.character(room["case"],2)[0])
        for item in state["private"]:
            self.assertNotIn(item["text"], str(witness.knowledge(state,0)))

    def test_clock_grace_and_missions(self):
        room = self.store.get(self.auth["code"])
        room["players"][1].update(bot=False,seen=int(time.time())-50)
        self.assertEqual(game.view(room,0)["players"][1]["presence"],"reconnecting")
        room["players"][1]["seen"] -= 30
        self.assertEqual(game.view(room,0)["players"][1]["presence"],"absent")
        self.assertIn("error", self.move("clock",at=1))
        self.assertIn("error", self.move("wish",text="Too soon"))
        self.move("mission")
        self.assertTrue(self.state["completed"])
        self.assertNotIn("mission",str(self.state["players"]))

    def test_fixed_polly_clips(self):
        assets.synthesize.cache_clear()
        self.addCleanup(assets.synthesize.cache_clear)
        with patch.dict(os.environ, USE_POLLY="1"), patch("boto3.client") as boto:
            synth = boto.return_value.synthesize_speech
            synth.return_value = {"AudioStream":BytesIO(b"mp3")}
            for _ in range(2):
                status,headers,body = assets.asset("/voice-photo.mp3")
                self.assertEqual((status,headers["Content-Type"],body),(200,"audio/mpeg",b"mp3"))
            self.assertEqual(assets.asset("/voice-anything.mp3")[0],404)
            self.assertEqual(synth.call_count,1)
            self.assertEqual(synth.call_args.kwargs["Text"], assets.LINES["photo"])
