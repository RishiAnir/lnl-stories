# Last Train to Vale: story bible

## Premise
The last train of the night on the Vale Line grinds to a halt in the deep-bore tunnel between stations. The third rail loses power. The emergency battery lasts 90 minutes. You are the overnight track inspector riding the tail car. Three passengers didn't get off at the previous stop. One knows the tunnels better than the transit map. Above, a crew with a thermal lance is burning through the tunnel wall from the adjacent abandoned station — they aren't rescue. Three parts over about four hours real time.

## Characters
- **You**: Track Inspector, early 30s. Orange hi-vis vest over a charcoal hoodie, white hard hat with a dual-beam headlamp, clipboard, radio on shoulder strap, steel-toe boots. Practical, reads the tunnel like a book, tired of the overtime.
- **Mac (Operator McAllister)**: Late 50s, navy transit uniform with the eagle patch, silver dispatcher headset, thermos clipped to the cab console. Calm voice, runs the checklist aloud. Hides a nitroglycerin bottle in his breast pocket; the stop jarred his chest.
- **Priya**: Med student, late 20s. Scrubs under a teal puffer jacket, rolling carry-on, stethoscope looped like a necklace. Clinical, decisive, takes vitals without asking. She was reading a cardiology textbook when the lights died.
- **Ellis**: 30s, "The Map." Layers of thrift-store flannel and a waxed canvas jacket, fingerless gloves, heavy satchel stuffed with printed GIS tiles, chalk, spare 18650s. Urban explorer / drainer. Knows every cross-passage, vent shaft, and abandoned platform. Not homeless — unhoused by choice. Speaks in landmarks, not street names.
- **The Breach Crew** (Part 2+): Three figures in dark Carhartt, mining headlamps, respirators. Thermal lance, sledgehammers, a battery cart. Heard first as vibration in the rails, then voices on the open radio channel. Scrap thieves hitting the copper feeder cables in the abandoned station, now realizing a train is stuck next to their score.

## Sets (already built, in assets/sets.js)
trainCar (bench rows, stanchions, emergency hatch, end-door window, flickering LED strips), cab (dead console, radio handset, windshield into black), tunnelWalk (ballast, third-rail cover boards, cable trough, emergency niche with blue phone), maintNiche (expanded refuge: bench, tool locker, vent grate, faded system map), abandonedPlatform (cracked tile, VALE mosaic under grime, bricked exit, rusted turnstiles), ventShaft (vertical: ladder rungs in concrete, stopped fan blades, pinprick of daylight far up), trackCrossing (diamond frog, throw lever, signal relay box, standing water).
UI cards (assets/ui.js): radioStatic, batteryMeter (train %), phoneScreen (time, NO SERVICE), mapOverlay (official vs Ellis chalk), endCard.
Lighting: TRAIN (cool white LED, 10% flicker), EMERGENCY (red floor strips only, 3% lux), HEADLAMP (sharp cones in pitch black), VENT (single white shaft from above, dust motes).

## Outline
1. **The Stop** (1:15 AM): Train shudders to a halt. Third rail goes dead. Emergency strips kick on. Mac grabs his chest, drops the mic. You catch it. Priya is already cutting his uniform open. Ellis stands in the end-door window of the next car: "Cross-passage 400 meters back. Abandoned platform. We walk." Cliffhanger: Radio crackles — Dispatch: "Rescue train ten minutes out." But the rail vibration says *two* heavy engines approaching from *behind* — the wrong direction.
2. **The Dark** (1:45–2:30 AM): Battery at 40%. Mac unconscious, stable. You, Priya, Ellis move the group back through the tunnel. Ellis marks the path in chalk: arrows, hazard X's. You find the cross-passage door seized; Ellis pops it with a pry bar from his bag. Inside the abandoned platform, the air is warmer. Thermal lance glow bleeds through the bricked wall. Voices: "Cut the feeder. Train's empty." Midway twist: Your shoulder mic squawks — Dispatch again. Ellis smashes the speaker: "They're listening. Mac's cab mic is still hot." Cliffhanger: The lance pierces the brick. A jet of white flame licks into the niche. A voice through the hole: "Well, well. Passengers."
3. **The Breach** (3:00 AM–Dawn): Siege in the dark. Battery at 12%. Ellis rigs the third-rail ground strap to the standing water at the breach — one shot, car battery amps. Priya preps the emergency hatch. You run the relay box at the crossover: throw the switch, fake a red signal on their locomotive telemetry. The breach crew retreats, blinded, into their own gas. Real rescue — fire helmets, blue lights — descends the vent shaft. Final image: The emergency hatch blows open onto a snow-dusted street. A transit supervisor hands you a coffee. "End of the line, Inspector."

## Story Rules
- Open every part on its hook: the strangest or most dangerous fact, first sentence. Part 1 opens on the vibration in the rails *before* the lights die.
- Something happens every few seconds: actions, radio clicks, medical beats, chalk marks. No equipment lists, no tunnel history lectures.
- Characters talk. Mac runs checklists in quotes. Priya narrates vitals. Ellis speaks in bearings ("Left at the sump, 20 meters"). Let them argue about the plan.
- A twist midway through each part, and a twist plus a question at the end.
- Survival detail only inside an event (prying a seized door, not explaining why third rail is 600V DC).
- At most two numbers on screen per part, shown as pictures: Battery % and Time. Time passing shown on phoneScreen or wall clock in maintNiche.
