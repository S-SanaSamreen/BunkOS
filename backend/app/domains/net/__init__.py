"""NET — Dealer, distributor and sub-dealer network models.

Implements SRS §5.9 — Dealer, distributor and sub-dealer network (§5.9).

Contains models for:
- Dealer: independently operated licensed dealer with hierarchy
- Distributor: supplies dealers in a defined territory  
- SubDealer: operates within a distributor's territory
- Status enums for each tier
- Relationship models for network structure
"""