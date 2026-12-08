---
name: feedback-decide-dont-ask-tech
description: When the user says "think before develop", plan and decide technical trade-offs myself; they rejected a multiple-choice question on grain/plan cols/test build
metadata:
  type: feedback
---

On 6-Nov-2026 the user rejected my AskUserQuestion (row grain, plan columns, whether to run a test build) for the ST-ARTICLE report and just repeated the request + "think before develop".
**Why:** "think before develop" means: investigate and design carefully, then build - not hand technical trade-offs back to them. (They did answer earlier questions about UX choices - who formats, toolbar layout.)
**How to apply:** decide technical matters (grain, columns, build strategy) with sensible defaults, state the decisions + reasons briefly, then build; reserve questions for genuine business/UX choices.
Related: [[v2pulse-st-article-explorer]]
