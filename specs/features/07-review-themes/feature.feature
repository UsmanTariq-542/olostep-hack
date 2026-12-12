Feature: Review Themes
  Customer reviews of each restaurant are grouped into themes with counts and real quotes.

  Scenario: Themes with evidence
    Given 30 reviews for a restaurant
    When themes are generated
    Then each theme has an English label, a count, and at least one verbatim quote with the source URL

  Scenario: Roman Urdu is understood, quotes are untouched
    Given a review "khana thanda tha aur delivery late thi"
    When themes are generated
    Then it can count toward "cold food" or "late delivery"
    And the quote shown is the original text

  Scenario: Counts cannot exceed reviews
    When themes are generated
    Then no theme count is greater than the number of reviews supplied

  Scenario: Quotes must exist
    When the LLM returns a quote
    Then it is kept only if it appears verbatim in the supplied reviews

  Scenario: Too few reviews
    Given fewer than 5 reviews
    When themes are generated
    Then no themes are produced for that restaurant
