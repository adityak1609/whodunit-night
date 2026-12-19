"""A Strands director chooses the dramatic beats. Only approved text reaches players."""

import json
import logging
import os
import secrets
from random import SystemRandom

from .mystery import CAST, derive, make_truth, verify
from .venues import VENUES

BEATS = {
    "toast": "Raise an imaginary glass. What would you rather leave behind this year?",
    "debt": "If Vale had offered to clear one debt, what would you have asked for?",
    "promise": "Make a New Year’s resolution your character has no intention of keeping.",
    "alibi": "Give us your best ten-second alibi. Who at this table could back you up?",
    "secret": "Name one thing you hope the others never learn about you.",
    "trust": "Who would you trust with a secret, and who would sell it by breakfast?",
    "regret": "You have one minute to turn back the clock. What would you change?",
    "pact": "Pick an ally. What could you offer them in return for their silence?",
    "suspicion": "Who do you suspect, and which piece of evidence could change your mind?",
}

SYSTEM = """Direct an interactive New Year's Eve murder mystery. Choose the order of the three
traces for suspense and one guest to put in the spotlight each round. Match the question to
their occupation. Move from light roleplay to suspicion. You may only use the supplied codes.
Return only a JSON array of three objects like {"trace":"key","guest":0,"beat":"debt"}.
Each object has one trace, guest index and beat. Never repeat any of these across rounds."""


def plan(case, eligible, run_agent=None):
    axes = VENUES[case["truth"]["venue"]]["axes"]
    guests = {i: CAST[case["truth"]["cast"][i]][1] for i in eligible}
    if run_agent:
        try:
            # No player input, secrets, cards, or solution in the agent's context.
            prompt = json.dumps({"guests": guests, "traces": axes, "questions": BEATS})
            raw = str(run_agent(prompt))
            result = json.loads(raw[raw.index("["):raw.rindex("]") + 1])
            if (len(result) == 3 and {x["trace"] for x in result} == set(axes)
                    and len({x["guest"] for x in result}) == 3
                    and len({x["beat"] for x in result}) == 3
                    and all(type(x["guest"]) is int and x["guest"] in guests
                            and x["beat"] in BEATS for x in result)):
                return [{"trace": x["trace"], "guest": x["guest"], "beat": x["beat"]}
                        for x in result], "Bedrock · Strands"
        except Exception as error:
            logging.warning("Director fallback (%s)", type(error).__name__)
    rng = SystemRandom()
    topics = [secrets.choice(group) for group in
              (["toast", "promise"], ["debt", "alibi", "secret", "pact"], ["trust", "regret", "suspicion"])]
    order = [axes[0], *rng.sample(axes[1:], 2)] if axes[0]=="photo" else rng.sample(axes,3)
    return [{"trace": t, "guest": i, "beat": b} for t, i, b in
            zip(order, rng.sample(eligible, 3), topics)], "House script"


def bedrock(prompt, system=SYSTEM, records=None):
    from botocore.config import Config
    from strands import Agent, tool
    from strands.hooks import BeforeModelCallEvent
    from strands.models import BedrockModel

    model = BedrockModel(
        model_id=os.getenv("MODEL_ID", "us.amazon.nova-micro-v1:0"),
        region_name=os.getenv("AWS_REGION", "us-east-1"),
        max_tokens=220, temperature=0.65, streaming=False,
        boto_client_config=Config(connect_timeout=2, read_timeout=6, retries={"total_max_attempts": 1}),
    )
    tools = []
    if records is not None:
        @tool
        def consult_evidence(ids: list[str]) -> dict:
            """Retrieve up to three named lines from this witness's public evidence.

            Args:
                ids: Record identifiers in the supplied catalogue.
            """
            return {key: records[key] for key in ids[:3] if key in records}

        tools.append(consult_evidence)

    agent = Agent(model=model, tools=tools, system_prompt=system, callback_handler=None, retry_strategy=None)
    budget = 2 if tools else 1

    def limit(event):
        nonlocal budget
        if budget <= 0:
            event.cancel = "Interview limit reached."
        budget -= 1

    agent.hooks.add_callback(BeforeModelCallEvent, limit)
    return agent(prompt)


def direct(case, run_agent=None):
    case["plan"], case["director"] = plan(case, list(range(len(case["truth"]["cast"]))), run_agent)
    # Reserve the speaking parts for anyone without a document first.
    # Preserve the director's order and as many preferred speakers as possible.
    holders = {c["owner"] for a in case["acts"].values() for c in a["cards"] if c["link"] is not None}
    waiting = list(set(range(len(case["truth"]["cast"]))) - holders)
    SystemRandom().shuffle(waiting)
    for step in case["plan"]:
        if step["guest"] in waiting:
            waiting.remove(step["guest"])
    for step in case["plan"]:
        if not waiting:
            break
        if step["guest"] in holders:
            step["guest"] = waiting.pop()
    for step, guest in zip(case["plan"], waiting):
        step["partner"] = guest
    return case


def local_case(size,venue="hotel"):
    case = derive(make_truth(size,venue=venue))
    verify(case)
    return direct(case, bedrock if os.getenv("USE_BEDROCK") == "1" else None)
