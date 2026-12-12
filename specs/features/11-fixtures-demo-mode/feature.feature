Feature: Fixtures mode and demo data
  The whole product works without Olostep, for development and as the demo safety net.

  Scenario: Fixtures mode runs offline
    Given FIXTURES_MODE=1 and no Olostep key
    When I run the flow for Eastern Oven in Johar Town
    Then discovery and collection are answered from tests/fixtures and a Brief is produced

  Scenario: Health shows the mode
    When I call GET /health
    Then fixtures_mode reflects the setting

  Scenario: Seed script
    When I run the seed script
    Then a demo Owner and the Eastern Oven Business with its Basket prices exist

  Scenario: Real responses only
    Then every file in tests/fixtures is an unedited Olostep response
