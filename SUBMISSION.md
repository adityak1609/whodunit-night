# Whodunit Night

**Ten friends. Four cities. One murderer. Even the host gets to play.**

New Year’s Eve is the one night our whole group can get on a call. A murder mystery usually costs us one player, the person who reads the answer and runs the game. Whodunit Night gives that person a secret too.

At midnight, hotelier Adrian Vale is found dead at the Frostfall Hotel masquerade. Each phone receives a character, a secret mission and a private observation. Friends improvise alibis on their usual call and interview hotel staff. One guest knows when Vale died. Another has the camera repair note. Together they can tell whose photograph proves an alibi.

## The moment to watch

A guest leaves in the second act. Their character stays on the ballot. A different phone receives a less specific hotel record that preserves the same deduction. The missing guest’s original statement stays sealed.

[Watch the 2 minute 57 second demo](demo/Whodunit-Night.mp4) or choose **Try a solo demo** and **Simulate a dropout** to play through the handoff.

## How we keep the mystery fair

We choose the culprit first. Every observation comes from the same hidden record of camera sightings, masks and keys. A solver tries all the suspects before the first deal. Any two traces must leave room for debate. All three must identify exactly one guest. The solver checks the evidence again after a dropout.

After the vote, players can remove one document from the replay and watch a second suspect come back into contention. The night ends with awards, fireworks, shared resolutions and a downloadable group postcard.

## Where AWS fits

The AWS implementation uses Step Functions to prepare the case. A Strands agent on Amazon Bedrock chooses the reveal order, speakers and roleplay questions. The director never receives the solution. A witness agent can consult shared evidence and select verified lines. Amazon Polly narrates the story. Lambda enforces the rules, DynamoDB stores room revisions, and API Gateway WebSockets send a different view to each phone.

We tested 800 cases and all 6,000 single-seat departures across them. Ten isolated Chrome sessions also played through a reconnect, a dropout and the final vote. The recording shows a local game with the built-in director script. AWS calls were tested with stubs. The stack has not been deployed.
