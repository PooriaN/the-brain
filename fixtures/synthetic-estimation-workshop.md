# Synthetic estimation workshop transcript

SYNTHETIC FIXTURE. Invented to test The Brain. The people, client and numbers are not real.

Participants: Ana (delivery lead, decision owner for estimates), Ben (solution architect), Chloe (developer).

Ana: Single sign-on is in scope. Integration with their identity provider is six person-days of build and two person-days of testing.

Ben: Invoices are in scope. We read them from their billing API: four person-days of build and one person-day of testing, assuming the billing API already exposes the PDFs.

Ana: Live chat is out of scope for phase one; the client keeps their existing support tool.

Chloe: Accessibility is five person-days of build as the base case. The high case is eight if their design system is not accessible.

Ben: We do not know yet whether French is needed at launch. Let's mark languages as to be decided.

Ana: Proposed rule for the team: for any single sign-on integration with an existing identity provider, we budget at least two person-days of testing. Ben, Chloe, do you agree?

Ben: Agreed.

Chloe: Agreed.

Ana: As delivery lead I confirm that as our standard from now on.

Chloe: Maybe we should always add a twenty percent buffer to integrations?

Ben: Not sure, let's think about it.
