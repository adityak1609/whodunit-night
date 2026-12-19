"""No network calls. Exercise the Lambda boundaries and real Strands SDK."""

import base64
import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from botocore.client import BaseClient
from botocore.exceptions import ClientError

from backend.server import aws, evidence
from web import assets


class CloudTests(unittest.TestCase):
    def test_http_assets(self):
        for path in ["/", "/config.js", "/night.css", "/night.js", "/frostfall.png",
                     "/trial.css", "/trial.js", "/display.js", "/cameras.png", "/explore.js", "/explore.css",
                     "/scene-hotel.png", "/scene-express.png", "/scene-lodge.png"]:
            response = assets.handler({"rawPath": path}, None)
            self.assertEqual(response["statusCode"], 200)
            self.assertLess(len(json.dumps(response)), 6 * 1024 * 1024)
            self.assertTrue(base64.b64decode(response["body"]))
        for path in ["/../run.py", "/assets.py", "/backend/server/mystery.py"]:
            self.assertEqual(assets.asset(path)[0], 404)

    @patch.dict(os.environ, TABLE="night", WORKFLOW="test", AWS_DEFAULT_REGION="us-east-1",
                AWS_ACCESS_KEY_ID="local", AWS_SECRET_ACCESS_KEY="stub", AWS_EC2_METADATA_DISABLED="true")
    def test_lambda_workflow_via_sdk(self):
        template = yaml.load(Path("template.yaml").read_text("utf-8"), Loader=yaml.BaseLoader)
        states = template["Resources"]["PrepareCase"]["Properties"]["Definition"]
        records, pushes, calls, prompts = {}, [], [], []

        def fake_api(client, operation, args):
            calls.append(operation)
            if operation == "StartSyncExecution":
                payload = json.loads(args["input"])
                current = states["StartAt"]
                while True:
                    step = states["States"][current]
                    self.assertEqual(set(payload), {"draft", "size", "venue"} if current == states["StartAt"] else {"draft", "size"})
                    payload = aws.writer({**payload, "step": step["Parameters"]["step"]}, None)
                    self.assertEqual(set(payload), {"draft", "size"})
                    if "Next" not in step:
                        return {"status": "SUCCEEDED", "output": json.dumps(payload)}
                    current = step["Next"]
            if operation == "PutItem":
                item = args["Item"]
                key = item["pk"]["S"]
                old = records.get(key)
                if old and "ConditionExpression" in args:
                    if args.get("ExpressionAttributeValues", {}).get(":previous") != old["revision"]:
                        raise ClientError({"Error": {"Code": "ConditionalCheckFailedException"}}, operation)
                records[key] = item
                return {}
            if operation == "GetItem":
                return {"Item": records.get(args["Key"]["pk"]["S"])}
            if operation == "PostToConnection":
                pushes.append(json.loads(args["Data"]))
                return {}
            if operation == "Converse":
                prompts.append(args)
                if "anonymous poll" in args["system"][0]["text"]:
                    allowed = json.loads(args["messages"][0]["content"][0]["text"])["cues"]
                    msg = json.dumps({"cue": next(iter(allowed))})
                    return {"output": {"message": {"role": "assistant", "content": [{"text":msg}]}},
                            "stopReason": "end_turn", "metrics": {"latencyMs": 1},
                            "usage": {"inputTokens": 95, "outputTokens": 12, "totalTokens": 107}}
                if "toolConfig" in args:
                    if len(args["messages"]) == 1:
                        msg = {"toolUse": {"toolUseId": "query", "name": "consult_evidence",
                                           "input": {"ids": ["hint", "unknown"]}}}
                        reason = "tool_use"
                    else:
                        msg = {"text": '{"opening":1,"say":["hint"]}'}
                        reason = "end_turn"
                    return {"output": {"message": {"role": "assistant", "content": [msg]}},
                            "stopReason": reason, "metrics": {"latencyMs": 1},
                            "usage": {"inputTokens": 140, "outputTokens": 22, "totalTokens": 162}}
                text = json.dumps([{"trace": k, "beat": b, "guest": i} for i, (k, b) in enumerate(
                    [("key", "toast"), ("mask", "debt"), ("photo", "trust")])])
                return {"output": {"message": {"role": "assistant", "content": [{"text": text}]}},
                        "stopReason": "end_turn", "metrics": {"latencyMs": 1},
                        "usage": {"inputTokens": 150, "outputTokens": 90, "totalTokens": 240}}
            raise AssertionError(operation)

        meta = {"connectionId": "a", "routeKey": "$default", "domainName": "example.com", "stage": "live"}
        aws.client.cache_clear()
        self.addCleanup(aws.client.cache_clear)
        with patch.object(BaseClient, "_make_api_call", fake_api):
            event = {"requestContext": meta, "body": json.dumps({"action": "demo"})}
            self.assertEqual(aws.socket_handler(event, None)["statusCode"], 200)
            self.assertEqual(calls.count("StartSyncExecution"), 1)
            self.assertEqual(len(pushes), 1)
            self.assertIn("state", pushes[0], calls)
            state = pushes[0]["state"]
            self.assertEqual(state["director"], "Bedrock · Strands", calls)
            self.assertEqual(prompts[0]["inferenceConfig"]["maxTokens"], 220)
            self.assertEqual(state["acts"][0]["key"], "key")
            self.assertNotIn(state["secret"], str(prompts))
            self.assertNotIn("truth", str(pushes))
            self.assertEqual(len(records), 2)
            store = aws.DynamoStore()
            room = store.get(state["code"])
            with self.assertRaises(aws.Conflict):
                store.save(room, 10)
            event["body"] = json.dumps({"action": "share", "code": state["code"],
                    "token": pushes[0]["token"], "round": 0, "suspect": state["private"][0]["suspect"]})
            aws.socket_handler(event, None)
            self.assertEqual(len(pushes[-1]["state"]["acts"][0]["facts"]), 10)
            event["body"] = json.dumps({"action": "ask", "code": state["code"],
                    "token": pushes[0]["token"], "index": 0, "question": "Any hint?"})
            with patch.dict(os.environ, USE_BEDROCK="1"):
                aws.socket_handler(event, None)
            self.assertEqual(pushes[-1]["reply"]["mode"], "Bedrock · Strands")
            self.assertEqual(calls.count("Converse"), 3)
            self.assertIn("lock register", pushes[-1]["reply"]["text"])
            self.assertNotIn(state["secret"], str(prompts))
            self.assertNotIn("unknown", str(prompts[-1]["messages"][-1]))
            with patch.dict(os.environ, USE_BEDROCK="1"):
                for action,fields in [
                    ("deduce",{"choice":evidence.combine("key",room["case"]["acts"]["key"]["data"])}),
                    ("next",{}),("predict",{"seat":0})]:
                    event["body"]=json.dumps({"action":action, "code":state["code"],
                                              "token":pushes[0]["token"],"round":0,**fields})
                    aws.socket_handler(event,None)
            self.assertEqual(pushes[-1]["state"]["caller"], "Bedrock · Strands")
            self.assertEqual(calls.count("Converse"),4)
            self.assertNotIn(state["secret"],str(prompts))
            self.assertNotIn(state["screenKey"],str(prompts))
            event["requestContext"]={**meta,"connectionId":"screen"}
            event["body"]=json.dumps({"action":"watch","code":state["code"],"token":state["screenKey"]})
            aws.socket_handler(event,None)
            audience = next(row["state"] for row in pushes[-2:] if row["state"].get("audience"))
            self.assertEqual(audience["phase"],"debate")
            self.assertNotIn("private",audience)
            self.assertNotIn(state["screenKey"],str(audience))
