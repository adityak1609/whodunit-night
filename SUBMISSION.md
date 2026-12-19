# Whodunit Night

**Ten friends. Four cities. One murderer. Even the host gets to play.**

New Year’s Eve is the one night our whole group can get on a call. A murder mystery usually costs us one player, the person who reads the answer and runs the game. Whodunit Night gives that person a secret too.

During the countdown, hotelier Adrian Vale is found dead at the Frostfall Hotel masquerade. Each phone receives a character, a secret mission and a private observation. Friends improvise alibis on their usual call. One guest knows when Vale died. Another has the camera repair note. Each enters the other guest’s information to unlock the records and prove an alibi.

In Detective mode everyone investigates together. In Deception the murderer knows, can bluff and can anonymously point to one real clue. The group predicts privately, challenges the leading suspects in 20-second defences, then solves the last deduction individually. A separate display lets the whole call follow the action without exposing anyone’s phone.

## The moment to watch

A guest leaves in the second act. Their character stays on the ballot. A different phone receives a less specific hotel record that preserves the same deduction. The missing guest’s original statement stays sealed.

[Watch the 2 minute 57 second demo](demo/Whodunit-Night.mp4) or choose **Try a solo demo** and **Simulate a dropout** to play through the handoff.

The current build adds two destinations beyond the hotel walkthrough. Investigate a locked train on the Aurora Express or follow a trail through the snow at Lantern Lodge. Each location has an illustrated map, three shared room puzzles and a different set of deductions. Eleven character abilities and secret pacts let friends help or betray one another without changing the verified evidence.

## How we keep the mystery fair

We choose the culprit first. Every observation comes from the same hidden record of camera sightings, masks and keys. A solver tries all the suspects before the first deal. Any two traces must leave room for debate. All three must identify exactly one guest. The solver checks the evidence again after a dropout.

After the vote, players can remove one document from the replay and watch a second suspect come back into contention. The night ends with awards, fireworks, shared resolutions and a downloadable group postcard.

## Where AWS fits

The AWS implementation uses Step Functions to prepare the case. A Strands agent on Amazon Bedrock plans the investigation and reacts to anonymous polls with validated prompts. The director never receives the solution. A witness agent can consult shared evidence and select verified lines. Amazon Polly narrates the story. Lambda enforces the rules, DynamoDB stores room revisions, and API Gateway WebSockets send a different view to each phone and the read-only display.

We tested 1,200 cases and all 9,000 single-seat departures across them. Ten isolated Chrome sessions also played through a reconnect, a dropout and the final vote. The recording shows a local game with the built-in director script. AWS calls were tested with stubs. The stack has not been deployed and the game has not yet been tested with a human group.
