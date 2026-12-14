# Delta spec: pricing

## ADDED Requirements

### Requirement: Bulk discount
A line of 10 or more items SHALL cost 85% of its gross price, rounded down to whole cents.
A line of fewer items SHALL cost its gross price.

#### Scenario: Ten items get the bulk price
- **WHEN** a line has 10 items at 333 cents
- **THEN** the line total is 2830 cents (85% of 3330 is 2830.5, rounded down)

#### Scenario: Nine items pay full price
- **WHEN** a line has 9 items at 333 cents
- **THEN** the line total is 2997 cents
