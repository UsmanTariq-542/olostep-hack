Feature: Business setup
  The Owner describes their Business, picks a Service Area and confirms their Basket prices.

  Scenario: Create a Business
    Given I am logged in
    When I submit a name, an optional website, an optional Foodpanda URL and a Service Area
    Then a Business is created under my account

  Scenario: Service Areas come from a preset list
    When I request the service areas
    Then I get Lahore neighbourhoods each with neighbouring area ids

  Scenario: Own menu from a Foodpanda page
    Given my Business has a Foodpanda URL
    When I request own-menu extraction
    Then Basket prices found on that page are returned with source "foodpanda"
    And Basket items not found have a null price

  Scenario: Own menu from the website
    Given my Business has a website and no Foodpanda URL
    When I request own-menu extraction
    Then RivalBite looks for the menu page and returns any Basket prices with source "website"

  Scenario: Owner confirms or fills prices manually
    Given extraction returned some null prices
    When I submit the Basket prices form with the missing values
    Then those prices are stored with source "manual"

  Scenario: A Run can use a partial or empty Basket
    Given I save the Basket with some or all prices blank
    And I have a valid Competitor Set
    When I start a Run
    Then the Run is queued
    And only the Basket Items with confirmed prices are eligible for price comparisons
