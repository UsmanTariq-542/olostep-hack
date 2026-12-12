Feature: Hackathon submission assets
  What judges and the public see.

  Scenario: README lets a stranger run it
    Given a fresh machine with Python, Node and PostgreSQL
    When someone follows the README
    Then the app runs, in fixtures mode without any API key

  Scenario: README explains Olostep usage
    Then it lists each Olostep call (search, scrape with llm_extract, map), why, and what it returned in testing

  Scenario: Demo video
    Then it is under 3 minutes, shows login, setup, competitors, progress, the Brief with evidence, a Re-run, and states the example brand is only an example

  Scenario: Post
    Then it is on X and LinkedIn, tags @olostep, and includes the repo link

  Scenario: Repo hygiene
    Then the repo is public with an MIT licence and no secrets in history
