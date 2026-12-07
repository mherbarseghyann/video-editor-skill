# Brainstorm

Read this after you have watched every clip (LOG.md) and before you write the plan.
A good film comes from a good idea about this footage, not from a template. Spend the thinking here, then build fast.

## 1. Find the raw material (from LOG.md)

Write five short lists. One line each, with the source and time.

- **Moments:** the 5–8 strongest real moments: a reaction, a reveal, a result, a mistake, a laugh.
- **Motion:** shots with movement that can carry a cut: a door, a hand, a pan, a turn, a throw.
- **Sound:** what the footage says or sounds like: a line that lands, a crowd, a machine, a click.
- **Facts:** names, numbers, places, dates the film can show (check each against the source).
- **The surprise:** what a viewer would not expect from this subject.

## 2. Three directions

Write three different directions. Each one changes the film, not only the music.

| Field | What to write |
|---|---|
| Name | two or three words |
| Idea | one sentence: what the viewer remembers |
| Hook | what frame 0 shows and what the first line says |
| Shape | the acts in order, with the turn |
| Energy | calm, steady or high; where the contrast is |
| Words | the 2–4 lines on screen, written out |
| Moves | the 2–3 techniques from the list below, and where |
| Risk | what could make it fall flat |

Make the three directions differ on purpose: one close to the brief, one that leads with the surprise, one that changes the point of view
(the customer's eyes, a countdown, a before/after, one person's day).

## 3. Choose

Score each direction from 1 to 5 on these, and add the scores:

- **Hook:** would a stranger stop scrolling at frame 0?
- **Footage fit:** does the footage hold it up, with no shot used twice and no gaps to fill with text?
- **One idea:** can the viewer say what it was about?
- **Fun:** is there a moment people would watch again or send to a friend?
- **Brief:** does it do what the person asked, for their audience and platform?

Recommend the highest score, say why in one line, and keep the other two in the plan as alternatives.
When two are close, pick the one with the stronger first second.

## Techniques that make a film fun (pick 2–3, never all)

| Technique | How in edit.json | Works for |
|---|---|---|
| Cut on the beat, hit on the drop | shots and cues at "beat:N", "mark:drop"; a silence before it | any film with music |
| Speed ramp into a moment | "speed": [[0, 2.5], [0.6, 0.35], [1, 1]] | sport, action, reveals |
| Match cut | end a shot on a motion, start the next on the same motion | product, travel, process |
| Whip between places | "trans": "whip-left" with a "whoosh" cue | energy, change of place |
| Reframe on a key word | the next shot is the same source, "zoom" 10 % or more tighter | talks, interviews |
| Typed line | "verb": "type", "caret": true, then "outVerb": "backspace" | prompts, questions, product names |
| Count-up | "verb": "count" on "1,200 cups" | results, milestones |
| Word by word | "split": true on a 2–4 word headline | the turn, the sign-off |
| Burst of stills | layout "burst" on the drop | many photos, events |
| Photos as prints | layout "prints" | memories, teams, before/after |
| Split screen | layout "split" with two panels | before/after, two sides, call and answer |
| Freeze on the peak | "freeze" + "freezeAt", a headline over it | the funniest or best moment |
| Silence, then hit | music "silences" before the drop, an "impact" cue | the turn |
| Light/dark flip | a "color" shot or a dark block between chapters | rhythm in fast films |

## Self-review before you show the plan

- Does frame 0 work with the sound off?
- Is every line on screen worth reading? Cut any line the picture already says.
- Where does the energy change? A film with no change is flat, however fast it cuts.
- Is there one moment that would make someone smile or say "wait, again"? If not, find it in LOG.md.
