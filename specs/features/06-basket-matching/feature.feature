Feature: Basket matching
  Menu items from different restaurants are mapped to the shared Basket so prices are comparable.

  Scenario: Obvious match by rule
    Given a menu item "Zinger Burger" priced Rs. 500
    When matching runs
    Then it maps to the Basket Item "zinger_burger" without calling the LLM

  Scenario: Size is respected
    Given items "Large 13 inch pizza" and "Small pizza"
    When matching runs
    Then they map to different Basket Items by size

  Scenario: LLM maps ambiguous names
    Given a menu item "Los Pollos" from category "Classic Toppings" priced "From Rs. 649"
    When matching runs
    Then the LLM maps it to a classic pizza Basket Item with the size from the data, or to none

  Scenario: Unmatched items are excluded
    Given a menu item that fits no Basket Item
    When prices are compared
    Then it is not part of any price gap

  Scenario: One item maps once
    When matching finishes
    Then no menu item maps to more than one Basket Item

  Scenario: Matches are visible
    When the Brief cites a price gap
    Then evidence lists the rival's item name and price that were matched
