# Operator interaction

Reconstructed exercise dialogue. The operator’s decision represents the fictional exercise role.

**Operator** · *exercise brief*

> Investigate why employees cannot sign in when the identity and hosting suppliers both report healthy components. Reproduce the failure and the correction in a local rehearsal, assign one owner for restoring service, and specify the evidence needed to close the incident.

**JAI** · *abridged*

> Both supplier health endpoints returned HTTP 200, but hosting rejected the mismatched interface revision and the portal returned HTTP 502. Aligning the revision restored sign-in. Should one supplier own the incident, or should the Service Integrator lead a joint investigation?

**Operator** · *synthetic decision*

> Give the Service Integrator overall ownership. Ask both suppliers for boundary evidence and require end-to-end sign-in evidence before closing.

**JAI** · *abridged*

> The integration pack records the shared investigation, each supplier’s responsibilities and the evidence required for live acceptance.

[Product and evidence](product.md)
