Feature: Action Brief
  A ranked, evidence-backed list of what the Owner should do.

  Scenario: Brief size and shape
    Given a completed analysis
    When the Brief is generated
    Then it has 3 to 5 Actions ranked from 1
    And each has a title, a why, at least one evidence link or quote, a confidence label and an effort label

  Scenario: Price gap Action
    Given the Owner's Medium pizza costs 1450 and the rival median is 1290
    Then a price_gap Action states both numbers and cites the rival item pages

  Scenario: Rival Deal Action
    Given two rivals run a Deal the Owner does not
    Then a rival_deal Action names them and cites the Deal text and URLs

  Scenario: Rival weakness Action
    Given a rival has a "late delivery" theme with 8 mentions
    Then a rival_weakness Action cites that count and quotes

  Scenario: Grounding validator rejects invented facts
    Given the LLM phrases an Action with a number not in its facts
    When validation runs
    Then the phrasing is rejected and retried once, then replaced by a templated sentence

  Scenario: Unavailable competitors are disclosed
    Given one Competitor failed to scrape
    Then the Brief lists it under unavailable with the reason

  Scenario: No evidence, no Action
    Given a candidate Action has no evidence URL
    Then it is dropped

  Scenario: Groq unavailable
    Given Groq keeps rate-limiting
    Then the Brief is returned with prose_available false and facts as plain text

  Scenario: Too little data
    Given fewer than 2 Competitors yielded data
    Then no Brief is produced
