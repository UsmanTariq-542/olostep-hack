Feature: Frontend shell
  The React app that hosts every screen, talks to the API, and works without the backend.

  Scenario: Unauthenticated visitor is sent to login
    Given I am not logged in
    When I open any page other than login or sign up
    Then I am redirected to the login page

  Scenario: Token is attached to API calls
    Given I am logged in
    When the app calls a protected API route
    Then the request carries my Bearer token

  Scenario: Expired token logs me out
    Given I am logged in with an expired token
    When the API answers 401
    Then I am sent to the login page and the token is cleared

  Scenario: App works against mock data
    Given the backend is not running and mock mode is on
    When I walk through setup, competitors, progress and the brief
    Then every screen renders using responses built from tests/fixtures
