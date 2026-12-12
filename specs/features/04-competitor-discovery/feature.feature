Feature: Competitor discovery and Competitor Set
  RivalBite finds similar nearby restaurants; the Owner edits the list.

  Scenario: Proposed Competitor Set
    Given my Business is in "Johar Town"
    When I ask RivalBite to discover competitors
    Then I get 4 Foodpanda restaurants from Johar Town or its neighbouring areas
    And my own Business is not in the list

  Scenario: Never more than 5
    When I submit a Competitor Set with 6 entries
    Then the API answers 422

  Scenario: Remove a competitor
    Given a proposed set of 4
    When I remove one and save
    Then the stored set has 3 included Competitors

  Scenario: Add a competitor by Foodpanda URL
    When I add "https://foodpanda.pk/restaurant/odd7/delish-pizza-bar-johar-town"
    Then it appears in my set with its name filled in

  Scenario: Invalid URL
    When I add "https://example.com/pizza"
    Then the API answers 422 saying it must be a Foodpanda restaurant URL

  Scenario: Business not on Foodpanda
    Given my Business has only a website
    When I discover competitors
    Then I still get a proposed set
