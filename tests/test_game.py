import json
import random
import unittest
from copy import deepcopy
from itertools import combinations
from unittest.mock import patch

from backend.server import director, game, mystery, evidence
from backend.server.service import handle
from run import MemoryStore


class CaseTests(unittest.TestCase):
    def test_800_cases_and_every_single_dropout(self):
        rng = random.Random(493)
        for count in range(4, 12):
            for _ in range(100):
                truth = mystery.make_truth(count, rng)
                case = mystery.derive(truth, rng)
                mystery.verify(case)
                director.direct(case)
                leads = [c["owner"] for a in case["acts"].values() for c in a["cards"] if c["link"] is not None]
                speakers = {s[k] for s in case["plan"] for k in ("guest", "partner") if k in s}
                self.assertEqual(len(set(leads)), min(count, 6))
                self.assertEqual(set(leads) | speakers, set(range(count)))
                self.assertEqual({p["photo"].split()[-1] for p in truth["profiles"]},
                                 set(evidence.SCENES["photo"]["choices"]))
                for act in case["acts"].values():
                    self.assertEqual(set(range(count)), {c["owner"] for c in act["cards"]})
                    self.assertTrue(all(c["owner"] != c["suspect"] for c in act["cards"]))
                for seat in range(count):
                    copy = deepcopy(case)
                    mystery.reseal(copy, seat, [i for i in range(count) if i != seat])
                    self.assertEqual(truth, copy["truth"])
                    self.assertEqual({truth["culprit"]}, mystery.solve(count, copy["acts"].values()))
                    for pair in combinations(copy["acts"].values(), 2):
                        self.assertGreaterEqual(len(mystery.solve(count, pair)), 2)
                    for act in copy["acts"].values():
                        self.assertNotIn(seat, [c["owner"] for c in act["cards"]])
                        backup, = [c for c in act["cards"] if c.get("archive")]
                        self.assertEqual(len(backup["allowed"]), 2)
                        self.assertNotIn("source", backup)

    def test_invalid_inputs_fail_closed(self):
        case = director.local_case(10)
        acts = case["acts"]
        for k, a in acts.items():
            for card in a["cards"]:
                card["allowed"] = [case["truth"]["profiles"][case["truth"]["culprit"]][k]]
        self.assertEqual(len(mystery.solve(10, acts.values())), 10)
        with self.assertRaises(ValueError):
            mystery.verify(case)
        for card in acts["mask"]["cards"]:
            card["allowed"] = []
        self.assertFalse(mystery.solve(10, acts.values()))
        with self.assertRaises(ValueError):
            mystery.verify(case)

    def test_director_cannot_write_evidence_or_leak_a_secret(self):
        case = director.local_case(10)
        before = deepcopy(case)
        def agent(prompt):
            self.assertEqual(set(json.loads(prompt)), {"guests", "traces", "questions"})
            return json.dumps([{"trace": key, "guest": i, "beat": beat, "leak": "unsafe"}
                for i, (key, beat) in enumerate(zip(mystery.AXES, director.BEATS))])
        director.direct(case, agent)
        self.assertEqual(case["director"], "Bedrock · Strands")
        self.assertNotIn("unsafe", str(case))
        director.direct(case, lambda _: '[{"trace":"invented"}]')
        self.assertEqual(case["director"], "House script")
        self.assertEqual(case["acts"], before["acts"])
        self.assertEqual(case["truth"], before["truth"])


class TableTests(unittest.TestCase):
    def setUp(self):
        self.store = MemoryStore()
        self.tokens = {}
        self.code = None
        for i in range(10):
            response = self.move(i, "create" if not i else "join", name=f"Player {i}", city=f"City {i%4}")
            self.tokens[i] = response[str(i)]["token"]
            self.code = response[str(i)]["state"]["code"]
        self.assertEqual(len(set(self.tokens.values())), 10)

    def move(self, who, action, **kwargs):
        msg = {"action": action, "code": self.code, "token": self.tokens.get(who), **kwargs}
        return handle(self.store, str(who), json.dumps(msg))

    def test_actual_room_privacy_and_vote_after_culprit_drops(self):
        self.assertIn("error", self.move(1, "start")["1"])
        data = self.move(0, "start")
        room = self.store.get(self.code)
        case = room["case"]
        culprit = case["truth"]["culprit"]
        ballot_id = game.suspect_order(case).index(culprit)
        people = list(range(10))
        for seat in people:
            packet = data[str(seat)]
            state = packet["state"]
            self.assertNotIn("token", packet)
            self.assertEqual(len(state["acts"]), 1)
            self.assertEqual(len(state["private"]), 1)
            self.assertEqual(state["secret"], mystery.character(case, seat)[2])
            self.assertNotIn("role", str(state["players"]))
            self.assertEqual(state["suspects"], data["0"]["state"]["suspects"])
            for other in people:
                if other != seat:
                    self.assertNotIn(mystery.character(case, other)[2], str(packet))
            for protected in ("digest", "profiles", "culprit", "truth", "backup"):
                self.assertNotIn(protected, json.dumps(packet))
        self.assertIn("error", self.move(0, "next", round=0)["0"])
        self.assertIn("error", self.move(1, "share", round=0,
            suspect=data["0"]["state"]["private"][0]["suspect"])["1"])
        for index in range(3):
            if index == 1:
                sealed = data[str(culprit)]["state"]["private"][0]["text"]
                data = self.move(culprit, "leave")
                people.remove(culprit)
                self.assertTrue(data[str(culprit)]["closed"])
                self.assertIn("error", self.move(culprit, "resume")[str(culprit)])
                self.assertNotIn(sealed, str(data))
                self.assertEqual(sum(c["archive"] for i in people for c in data[str(i)]["state"]["private"]), 1)
            for i in people:
                for card in data[str(i)]["state"]["private"]:
                    setting = None
                    if "sync" in card:
                        fields = case["truth"]["records"]["photo"]
                        setting = f"{fields['slow']} min" if card["sync"]["field"] == "camera delay" else evidence.clock(fields["minute"])
                    data = self.move(i, "share", round=index, suspect=card["suspect"], setting=setting)
                    self.assertNotIn("error", data[str(i)])
            key = case["plan"][index]["trace"]
            final = evidence.combine(key, case["acts"][key]["data"])
            if index < 2:
                self.assertIn("error", self.move(people[0], "next", round=index)[str(people[0])])
                self.move(people[0], "deduce", round=index, choice=final)
            data = self.move(people[0], "next", round=index)
            if index < 2:
                for i in people:
                    data = self.move(i, "predict", round=index, seat=ballot_id)
                data = self.move(people[0], "continue", round=index)
        self.assertEqual(data[str(people[0])]["state"]["phase"], "vote")
        for i in people:
            self.assertNotIn("verdict", data[str(i)]["state"])
            data = self.move(i, "vote", seat=ballot_id, choice=final)
        self.assertNotIn("verdict", data[str(people[0])]["state"])
        data = self.move(people[0], "reveal")
        result = data[str(people[0])]["state"]["verdict"]
        self.assertEqual((result["culprit"], result["correct"]), (ballot_id, 9))

    def test_resume_host_timeout_and_cover(self):
        self.move(0, "start")
        self.assertIn("error", self.move(55, "resume", token="wrong")["55"])
        self.assertIn("error", self.move(3, "takeover")["3"])
        data = self.move(55, "resume", token=self.tokens[4])
        self.assertEqual(data["55"]["state"]["me"], 4)
        self.assertTrue(data["4"]["closed"])
        self.assertIn("error", self.move(4, "ping")["4"])
        with patch("time.time", return_value=game.time.time() + 80):
            data = self.move(3, "takeover")
            self.assertEqual(data["3"]["state"]["host"], 3)
            data = self.move(3, "cover", seat=0, name="Player 0")
            self.assertTrue(data["0"]["closed"])
            self.assertTrue(data["3"]["state"]["players"][0]["away"])

    def test_keep_shared_records_through_multiple_departures(self):
        data = self.move(0, "start")
        who = next(i for i in range(1,10) if not data[str(i)]["state"]["private"][0]["link"])
        card = data[str(who)]["state"]["private"][0]
        data = self.move(who, "share", round=0, suspect=card["suspect"])
        facts = data["0"]["state"]["acts"][0]["facts"]
        for i in range(1, 10):
            data = self.move(0, "cover", seat=i, name=f"Player {i}")
        self.assertEqual(data["0"]["state"]["acts"][0]["facts"], facts)
        self.assertEqual(len(data["0"]["state"]["private"]), 9)
        mystery.verify(self.store.get(self.code)["case"])

    def test_expiry_and_bad_input(self):
        for raw in ("not json", "[]", "null", "{}", "x" * 4096):
            self.assertIn("error", handle(self.store, "test", raw)["test"])
        with patch("time.time", return_value=game.time.time() + 22000):
            self.assertIn("error", self.move(0, "resume")["0"])
