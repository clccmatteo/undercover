# UnderCover · Claims manifest

**The first question for a handler is “Which payment needs me?”** The next is “What justified that amount?” Keep the queue, the evidence and the answer within reach of one another. The queue is for scanning, the file is for review and the instructions are for reading.

## The visual idea

Use the rhythm of a travel manifest. Align place names, dates, identifiers and dollar amounts in a compact list. Carry one detail from the list into the open file. A small route marker beside the selected place becomes the beginning of a line through the agent’s recorded actions. An outlined square marks a payment waiting for a person. The line ends there until sign-off arrives.

The line represents work on the claim. Draw it from recorded events only. No fictional destinations, flight codes, completion percentages or implied sequence through all four states. Keep the travel reference in the typography and alignment. Omit decorative maps, ticket textures, KPI tiles, navigation sidebars and floating chat.

## Compose the first screen

At **1440 × 900**, use a compact masthead with UnderCover, Claims and Agent instructions. Under it, give roughly two fifths of the width to the manifest and the rest to one open file. Use the same baseline for the queue title and file identifier. Start with the first queue record selected. Opening a record never starts the agent.

| Manifest | Open file for CLM-1001 |
| --- | --- |
| Claims · 25 and a text filter for Waiting for sign-off with a live count | CLM-1001 · Trip delay · Waiting |
| **Rome, Italy** · Jun 18, 2026 | **Rome, Italy** · $420.00 claimed |
| CLM-1001 · Waiting · $420.00 | “My flight home from Rome on June 18 was canceled by Meridian Air about two hours before departure because of a crew problem.” |
| Further claims in source order | Hotel $245.00 · Meals $95.00 · Taxis $80.00 |

This is a reading-order sketch using the initial seed. Render the full story and original item descriptions in the file. The queue shows the incident date. Keep the submitted date separately labeled in the file. Draw live counts from the API. Filtering preserves source order, and clearing restores the previous position. Never switch files under a handler during refresh. If a signed claim leaves the filter, keep its receipt visible until the handler moves on.

- **Waiting.** Let the traveler’s own first sentence introduce the case in Instrument Serif. Continue the story in Sans without repeating the opening. Follow with documents, itemized amounts, policy, travelers, add-ons and history. Group long supporting records under labeled disclosures.
- **In progress.** Place the current action under the place name. On wide screens dock a narrow event log next to the evidence inside the file. Let the handler collapse it. Keep the latest action visible when collapsed. New events preserve focus, scroll and open documents.
- **Waiting for sign-off.** Lead with “Approved · Payment on hold.” Separate claimed and approved amounts. Put the reason, cited policy section, calculation and one filled “Review payment” control above the long evidence. Reveal handler selection and “Sign off $1,000.01” inline in place of that control for the boundary fixture. Use the actual amount in production. Cancel returns focus. Disable repeat submission while sending. On failure keep the hold visible and explain what happened.
- **Decided.** Lead with the outcome and reason. Link the citation to the relevant wording. Show simulated payment, pending payment, payment failure or no payment according to the record. A referral or decline ends at the decision. Show who signed and when only if recorded.
- **Instructions.** Use a single readable column, preserving the exact API text and line breaks. Return to the same claim and queue position.

At **390 × 844**, start with the manifest alone. Each row has place and amount on line one, ID and status below, with the date wrapping as needed. Open a full-width file with a labeled back link. Put the current action and expandable event history inline above evidence. Stack the payment review fields. At intermediate widths collapse the log first, then switch to one view when queue and file cannot both fit. At **320 px** allow all labels and document text to wrap.

## Visual rules for the build

[BRAND.md](BRAND.md) owns the palette and fonts. The measurements below are proposed additions for this pilot. Define them centrally before styling components.

| Role | Token choice |
| --- | --- |
| Paper and ink | Light #F0F4F5 / white / Midnight #073B4C. Dark #04232E / black / Sea Mist #CDD8DB. Rounded, outline-free panels separated by space. |
| Status | Waiting uses Coral #F78C6B and a circle. In progress uses Cerulean #118AB2 and a moving point. Sign-off uses Marigold #FFC145 and a square. Decided uses Sea Green #06D6A0 and a solid endpoint. Outline every marker in theme ink, since Sea Green, Marigold and Coral alone fall below 3:1 on white. Always include the label, in theme ink. |
| Action and feedback | Sea Green with Midnight text for the one primary action. Raspberry #EF476F marks a failure, with its text in theme ink. Keep small explanatory text in theme ink. |
| Type | Instrument Sans 32/36 for place, 20/24 for sections, 16/24 for reading, 14/20 for rows. Instrument Serif 24/32 for the opening quote. JetBrains Mono 13/20 for IDs and time, 16/24 for aligned USD values. Sizes and line heights in px, implemented in rem. |
| Geometry | Spacing steps 4, 8, 12, 16, 24, 32, 48 px. Panel radius 16 px, controls 8 px. Minimum touch target 44 px. Reading measure 65ch. Use a visible 2 px focus ring in theme ink. |
| Motion | One 180 ms transition advances the point when a step arrives. No looping motion. Reduced motion shows the new state immediately. Announce only the changed status politely. |

## Reference notes

Use the [ANO design article](https://ainativeoperators.ai/blog/gpt-6-3-astra-design) and [Design Hub index](https://ainativeoperators.ai/design-hub/agent/index.md) as a review method. These are the four decisions to adapt from the studies and their screenshots.

| Study | Apply here | Leave out |
| --- | --- | --- |
| [typeform-agents](https://ainativeoperators.ai/design-hub/typeform-agents) | Keep activity beside the record it explains. | Workflow editor, raw output and four fixed panes |
| [snobodi](https://ainativeoperators.ai/design-hub/snobodi) | Expand the current stage in place while preserving item visibility. | Obscuring popovers and a fixed delivery sequence |
| [order-item-edit](https://ainativeoperators.ai/design-hub/order-item-edit) | Open the confirmation directly below the amount being reviewed. | Editable claim amounts and hover-only affordances |
| [linear-changelog](https://ainativeoperators.ai/design-hub/linear-changelog) | Align event times beside short entries and emphasize the latest point. | Promotional images and oversized empty margins |

## Render review during implementation

1. Build the first slice with CLM-1001 and a clearly synthetic $1,000.01 approval. Inspect both before expanding to all states. Never assign the synthetic outcome to the Rome claim.
2. With Playwright, capture the queue, open file and sign-off review at 1440 × 900 and 390 × 844. Repeat at 320 px with the longest place, document and amount in the seed. Check both themes, keyboard-only navigation, reduced motion and 200% zoom.
3. Reject clipped text, horizontal page scroll, overlapping labels, low contrast, focus loss or unexpected movement during polling. Require 4.5:1 contrast for normal text and 3:1 for large text and meaningful graphics. At desktop size the pending payment amount and review action must be visible without scrolling. Allow at most one filled primary action per view.
4. Inspect the screenshots beside the source records. Can a reviewer identify the selected claim, who acts next and whether money has been released? Verify the distinction between claimed and approved amounts. Correct failures, render again and present the desktop and phone captures together for review.
