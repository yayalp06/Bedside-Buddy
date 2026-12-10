# Bedside Buddy presentation and demo

## Twenty-minute run of show

| Time | Slides | What to show |
| --- | --- | --- |
| 0:00–2:00 | 1 | Introduce the prototype, synthetic data, and the patient, staff, and family workflows. |
| 2:00–9:00 | 2–5 | Demonstrate the request, entertainment, and family access workflows. |
| 9:00–12:00 | 6 | Explain what moves from browser to Python to SQLite. Identify the local knowledge index. |
| 12:00–14:00 | 7 | Explain the startup fixes and what the automated tests covered. |
| 14:00–16:00 | 8–9 | Summarize what the prototype demonstrates and where it needs further evaluation. |
| 16:00–20:00 | 9 | Take questions. Keep the resolved request and family view available for follow-up. |

## Rehearse the live sequence

1. Open a fresh database using the user guide. Keep the browser next to the presentation. Sign in as `patient-demo`.
2. **Slide 2.** In **Talk with Buddy**, select **I would like water**. Pause to show the draft. Click **Confirm & save demo request** and show the new request in history. Submit family consent for `family-demo` and show that the connection starts pending.
3. **Slide 3.** Stay signed in as the patient. Under **Preferences & permissions**, allow entertainment. Open **A small moment of company**, select **Adult**, and choose a joke or short story. Show **Stop & withdraw permission**. A pending or acknowledged request does not interrupt entertainment. In **Music**, choose an instrumental track and press Play.
4. **Slide 4.** Sign in as `staff-demo`. In **Local request queue**, write an acknowledgement note and save. Select **resolve**, add a second note, and save again. In **Patient dashboard review**, select Alex Bennett and approve the pending consent with a demo reason.
5. **Slide 5.** With approval in place, share a care or meal update as staff. Sign in as `family-demo`, refresh the approved connection, and check **Meal updates** and **Care updates**. If time permits, send one message to the patient and another to staff. Return as assigned staff and verify both show up. Reply from the staff conversation. Return as the patient to show the resolved water request. Withdraw consent, switch back to the family view, and refresh to verify access ended.
6. If cloud mode is configured, preview Buddy’s voice, ask a follow-up question about a hobby, then play a joke or a short story. Follow the [cloud demo checklist](../app/CLOUD_SETUP.md). If the browser is unavailable, use the screenshots to walk through the local demo.

## Backup visuals

- [Home screen](../showcase/01_Home_Screen.jpg) and [saved request](../showcase/07_Saved_Request.jpg)
- [Pending review](../showcase/08_Staff_Pending_Review_Detail.jpg) and [approved staff view](../showcase/09_Staff_Approved_Access_Detail.jpg)
- [Resolved staff request](../showcase/10_Staff_Resolved_Request.jpg), [family connection](../showcase/12_Approved_Family_Connection.jpg), and [resolved patient history](../showcase/13_Patient_Resolved_Request.jpg)

## Questions and answers

**Does it need a paid AI account?** The required walkthrough runs with local knowledge and text input. Cloud conversation is optional and requires opt-in after configuration.

**What does the family account see?** The approved demo connection and updates or messages shared through it. Private notes, Buddy chat, and staff review stay outside that view.

**What did the final tests verify?** The test run covered authorized and denied actions, consent withdrawal, request status, local knowledge, simulated speech, and startup errors. HTTP handlers used in-memory test streams in the submission environment.

**What would a hospital need to validate?** Clinical fit, accessibility, data and identity controls, integrations, and operational procedures would require separate evaluation.

## Peer review and showcase

If a peer is available, ask them to run the demo from the user guide without coaching. Ask where they expected a draft to become saved, how they recognized a resolved request, and what the family could see before and after withdrawal. Record the date, observations, and any resulting fixes separately. The automated test log does not represent a peer session.
