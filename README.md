# Whodunit Night

A New Year’s Eve murder mystery for friends in different cities. Put the group on a voice or video call, open the game on separate phones, and meet at the Frostfall Hotel. Even the host gets to solve the case.

[Watch the narrated local demo](demo/Whodunit-Night.mp4) · [See the AWS stack](template.yaml) · [Read the solver](backend/server/mystery.py)

## Play locally

Use Python 3.12 or newer. From this folder in PowerShell, run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

Open [the hotel](http://127.0.0.1:8765/) and select **Try a solo demo** for one human and nine simulated players. In a real room, **Host a game** creates a six-character code. Share it with 4–11 people including the host. Everyone stays on their existing call. The game handles the private screens.

The default server binds to this computer. For a trusted Wi-Fi rehearsal, run `python run.py --host 0.0.0.0` and open the computer’s LAN address on all devices, including the host, so the invite link uses that address. Local HTTP is unencrypted. Use the deployed HTTPS site for separate cities. Local rooms live in memory until the process stops or the six-hour session expires.

## The three-minute walkthrough

1. **Meet the guests.** Start a room or the solo demo. Read your private role, secret and mission. The spotlight guest improvises an answer on the call. The host can set a shared countdown. Enable sound for narration and chimes.
2. **Compare evidence.** Share your observation. Two guests hold records that unlock a deduction together. For example, compare the medical report with a camera repair note to learn which timestamp proves an alibi. Interview staff for hints, answer the question and cross off suspects privately.
3. **Lose a guest in Act II.** Choose **Simulate a dropout** in the demo or **Guests → Cover seat** in multiplayer. The character stays on the ballot. Another player receives a substitute record privately. Share that fact and ask the understudy about public evidence.
4. **Make the accusation.** Solve all three acts, nominate friends for awards and cast your vote. After the last ballot, remove a document in the evidence replay to see which suspects become possible again. In solo mode the other ballots are simulated.
5. **Celebrate together.** Add a New Year’s resolution to the board and save a group postcard after the reveal. The countdown helps pace the party and never forces a vote.

A refresh or dropped connection preserves the seat in the same tab. A player can take over hosting from **Guests** after the host has been absent for 75 seconds. Use **Cover seat** only when a person is actually leaving. Already shared facts stay public.

## Why the case is solvable

The engine chooses the culprit first. It generates a consistent timeline, mask rack and locked passage. Guests have a camera sighting, a mask and a key. Each statement comes from that ledger. [The paired documents](backend/server/evidence.py) establish the correct camera time, reverse a mirrored view of the mask rack and identify the key stamp for the exit.

The solver evaluates the evidence without access to the culprit’s identity. A photo outside the ballroom at the instant of the attack clears a guest. The killer must also match the mask and key. Verification requires exactly the chosen culprit to survive all three tests and at least two candidates to survive any two. The engine rejects inconsistent cases before dealing.

If someone leaves, an unshared exact statement is retired. Suppose the killer wore a Fox mask and a missing guest’s card identified a suspect’s Owl mask. The replacement record says **Owl or Stag**. The original observation stays private, and Fox is still impossible for that suspect. For a matching suspect the replacement includes Fox. The solver runs again on every replacement. It never removes the absent character or rerolls the case.

## AWS implementation

| Component | Job |
| --- | --- |
| [Step Functions Express](https://docs.aws.amazon.com/step-functions/latest/dg/concepts-statemachines.html) | Runs the four preparation steps synchronously. Only a draft identifier and party size pass between tasks. |
| [Strands Agents](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/model-providers/amazon-bedrock/) and [Amazon Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-micro.html) | Nova Micro plans the order, spotlight guests and questions. A separate witness agent can consult shared evidence for the selected act. The server only renders validated lines. Neither agent is given the hidden solution. |
| [Amazon Polly](https://docs.aws.amazon.com/polly/latest/dg/API_SynthesizeSpeech.html) | Synthesizes a fixed set of narration clips. The browser can use its own voice when Polly is unavailable. |
| Lambda | Runs the workflow steps, handles room commands and serves the bundled site through an HTTP API. The game and writer use separate roles. |
| [API Gateway WebSockets](https://docs.aws.amazon.com/apigateway/latest/developerguide/apigateway-how-to-call-websocket-api-connections.html) | Sends a filtered view to each connection. The room code admits guests only before play. Each seat has a separate random reconnect token. |
| DynamoDB | Stores draft cases for ten minutes and rooms for six hours. Conditional writes prevent simultaneous moves from silently overwriting each other. Application checks enforce expiry even before TTL cleanup. |

The game displays **House script** when running without AWS or when the model response fails validation. **Bedrock · Strands** indicates an accepted model plan. Case facts are always produced by the same Python engine. Interviews are private to the asking player and limited to 24 questions per player per case. On AWS the question goes to Bedrock, so leave personal details out.

## Deploy a short-lived demo

Use the [AWS SAM CLI](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/install-sam-cli.html), Docker, and a signed-in AWS account with deployment permissions. This template targets **us-east-1** with the US Nova Micro inference profile. AWS resources can incur charges. Anyone with the deployed URL can create a game and trigger a model invocation. The stage throttles are for a small demo. Restrict access before public promotion and remove the stack after testing.

```powershell
sam validate --lint --region us-east-1
sam build --use-container
sam deploy --guided --stack-name whodunit-night --region us-east-1 --capabilities CAPABILITY_IAM
```

Open the **GameUrl** stack output. The browser fetches the WebSocket address from `/config.js`. Run the solo demo, check for **Bedrock · Strands**, and inspect **PrepareCase** in Step Functions. The workflow logs errors without including payloads. If the house script appears, check the Writer logs and the inference profile permissions. Remove the demo with `sam delete --stack-name whodunit-night --region us-east-1`.

To try the cloud director and interviews locally with a configured AWS identity, install `backend/requirements.txt`, set `$env:USE_BEDROCK = "1"` and `$env:AWS_REGION = "us-east-1"`, then launch the server. Set `$env:USE_POLLY = "1"` for cloud narration. These options make billable requests. Leave both flags unset for a fully local run.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m tests.browser_game
```

The browser test uses installed Chrome. The suite covers 800 generated cases, all 6,000 single-seat departures in those cases, multiple departures, a departing culprit, forged moves, private views, reconnects, votes, and invalid director output. It exercises the actual Strands SDK and Lambda code with stubbed AWS requests. The separate Chrome test creates ten isolated sessions and solves from the public board. These are local checks. A live deployment and a real Bedrock invocation are still unverified.

The hotel and camera illustrations were generated for this project. Local font licenses are included for [DM Sans](web/DM-Sans-LICENSE.txt) and [Playfair Display](web/Playfair-LICENSE.txt).
