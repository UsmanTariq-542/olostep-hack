Feature: Run orchestration
  A Run collects, analyses and produces a Brief in the background while the UI shows progress.

  Scenario: Start a Run
    Given complete Basket prices and a Competitor Set of at least 2
    When I start a Run
    Then I get a Run in status "queued" immediately

  Scenario: Progress is visible
    Given a running Run
    When I poll it
    Then each Competitor shows pending, scraping, done or failed

  Scenario: Completion
    Given all steps succeed
    Then the Run becomes "completed" and a Brief exists

  Scenario: One Competitor fails
    Given one of 4 Competitors fails to scrape after retries
    Then the Run still completes with that Competitor under unavailable

  Scenario: Not enough data
    Given only 1 Competitor yields data
    Then the Run ends "insufficient_data" with an explanatory message

  Scenario: Unexpected error
    Given the orchestrator raises an unexpected exception
    Then the Run ends "failed" with a safe message and no partial Brief

  Scenario: Credits shown
    Given a completed Run
    Then it reports credits used

  Scenario: Competitors collected in parallel with a limit
    Given 5 Competitors
    Then no more than 3 are scraped at the same time
