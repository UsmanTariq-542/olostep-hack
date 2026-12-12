Feature: Change Log
  Re-running shows what rivals really changed since the previous Run.

  Scenario: First Run has no Change Log
    Given an Owner's first completed Run
    Then the Brief's change_log is null

  Scenario: Price change detected
    Given a rival's Medium pizza was 1290 last Run and is 1190 now
    Then the Change Log has a price change with before 1290 and after 1190

  Scenario: Deal added or removed
    Given a rival has a Deal now that it did not have before
    Then the Change Log lists it as deal_added
    And a Deal that disappeared is listed as deal_removed

  Scenario: Nothing changed
    Given identical Snapshots in two Runs
    Then change_log.changes is an empty list and the UI says nothing changed

  Scenario: Rating change
    Given a rival's rating moved from 4.6 to 4.4
    Then the Change Log shows a rating change

  Scenario: Never fabricate
    Given no real change
    Then no change entries are created or altered to look interesting

  Scenario: Competitor missing from one side
    Given a rival has data now but had none last Run
    Then it is not reported as a price change
