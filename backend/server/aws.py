"""AWS adapters. Step Functions passes only a draft ID and party size between tasks."""

import json
import logging
import os
import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from .director import bedrock, direct
from .mystery import derive, make_truth, verify
from .service import Conflict, handle


@lru_cache(maxsize=4)
def client(service, url=None):
    return boto3.client(service, endpoint_url=url, config=Config(
        connect_timeout=2, read_timeout=21 if service == "stepfunctions" else 3,
        retries={"total_max_attempts": 1 if service == "stepfunctions" else 2}))


class DynamoStore:
    def __init__(self):
        self.db = client("dynamodb")
        self.table = os.environ["TABLE"]

    def get(self, code):
        row = self.db.get_item(TableName=self.table, Key={"pk": {"S": code}},
                               ConsistentRead=True).get("Item")
        if row and int(row["expires"]["N"]) > time.time():
            return json.loads(row["body"]["S"])
        return None

    def save(self, room, previous):
        args = {"ConditionExpression": "attribute_not_exists(pk)"}
        if previous:
            args = {"ConditionExpression": "revision = :previous",
                    "ExpressionAttributeValues": {":previous": {"N": str(previous)}}}
        try:
            self.db.put_item(TableName=self.table, Item={
                "pk": {"S": room["code"]}, "expires": {"N": str(room["expires"])},
                "revision": {"N": str(room["version"])}, "body": {"S": json.dumps(room)}}, **args)
        except ClientError as error:
            if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise Conflict from error
            raise

    def draft(self, key, data):
        self.db.put_item(TableName=self.table, Item={
            "pk": {"S": key}, "expires": {"N": str(int(time.time()) + 600)},
            "body": {"S": json.dumps(data)}})


def writer(event, context):
    store = DynamoStore()
    key, size, step = event["draft"], event["size"], event["step"]
    if not key.startswith("draft#"):
        raise ValueError("Bad draft ID")
    if step == "truth":
        data = {"truth": make_truth(size,venue=event["venue"])}
    else:
        data = store.get(key)
        if step == "derive":
            data = derive(data["truth"])
        elif step == "verify":
            verify(data)
            # Keep a playable plan even if the subsequent model task times out.
            direct(data)
            data["verified"] = True
        elif step == "direct" and data.get("verified"):
            direct(data, bedrock)
        else:
            raise ValueError("Invalid draft stage")
    store.draft(key, data)
    return {"draft": key, "size": size}


def workflow(size,venue="hotel"):
    key = "draft#" + secrets.token_hex(16)
    result = client("stepfunctions").start_sync_execution(
        stateMachineArn=os.environ["WORKFLOW"], input=json.dumps({"draft": key, "size": size, "venue":venue}))
    if result.get("status") != "SUCCEEDED":
        raise RuntimeError("Case workflow failed")
    case = DynamoStore().get(key)
    if not case or not case.pop("verified", False) or not case.get("plan"):
        raise RuntimeError("Missing verified case")
    verify(case)
    return case


def socket_handler(event, context):
    meta = event["requestContext"]
    if meta["routeKey"] in ("$connect", "$disconnect"):
        # Seat tokens are sent only inside WSS messages. A disconnected player
        # keeps the seat until they reconnect or the host covers it.
        return {"statusCode": 200}
    connection = meta["connectionId"]
    api = client("apigatewaymanagementapi", f'https://{meta["domainName"]}/{meta["stage"]}')
    try:
        outbox = handle(DynamoStore(), connection, event.get("body"), workflow)
    except Exception as error:
        logging.error("Move failed (%s)", type(error).__name__)
        outbox = {connection: {"error": "Game service unavailable. Please retry."}}

    def push(item):
        target, payload = item
        try:
            api.post_to_connection(ConnectionId=target, Data=json.dumps(payload).encode())
        except ClientError as error:
            if error.response["Error"]["Code"] != "GoneException":
                logging.warning("Delivery missed. Next sync will refresh the seat.")

    with ThreadPoolExecutor(max_workers=min(11, len(outbox) or 1)) as pool:
        list(pool.map(push, outbox.items()))
    return {"statusCode": 200}
