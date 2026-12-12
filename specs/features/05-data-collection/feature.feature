Feature: Data collection and Snapshots
  Olostep turns Foodpanda pages into structured Snapshots, cached and shared.

  Scenario: Menu Snapshot
    Given a Foodpanda restaurant URL
    When RivalBite collects it
    Then a Snapshot has menu items with integer PKR prices, Deals, rating and the source URL and fetch time

  Scenario: Reviews Snapshot
    When RivalBite collects the "/reviews" page of that restaurant
    Then the Snapshot has up to 30 reviews with text and date

  Scenario Outline: Price formats are parsed
    When the parser reads "<raw>"
    Then it returns <price> and minimum flag <min>
    Examples:
      | raw          | price | min   |
      | 1,212        | 1212  | false |
      | Rs. 600      | 600   | false |
      | Rs 1,099     | 1099  | false |
      | From Rs. 649 | 649   | true  |
      | Rs. 649.00   | 649   | false |
      | Free         | null  | false |

  Scenario: Empty extraction is retried
    Given the first extraction returns zero menu items
    When RivalBite collects the page
    Then it retries up to 2 times before marking the Competitor failed

  Scenario: Fresh cache is reused
    Given a Snapshot for the same URL is younger than 6 hours
    When another Run needs it
    Then no Olostep call is made

  Scenario: Stale cache is refreshed
    Given the latest Snapshot is older than 6 hours
    When a Run needs it
    Then the page is scraped again and a new Snapshot is stored

  Scenario: Credits are recorded
    When a Run collects data
    Then the credits used are summed on the Run
