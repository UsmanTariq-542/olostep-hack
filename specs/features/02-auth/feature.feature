Feature: Owner accounts
  Each Owner has their own Business, Runs and Briefs behind email and password login.

  Scenario: Sign up
    Given no account exists for "owner@example.com"
    When I sign up with that email and a valid password
    Then I receive an access token
    And my password is stored only as an argon2 hash

  Scenario: Duplicate sign up
    Given an account exists for "owner@example.com"
    When I sign up again with that email
    Then the API answers 409

  Scenario: Login with wrong password
    When I log in with a wrong password
    Then the API answers 401 and no token is issued

  Scenario: Protected routes need a token
    When I call GET /businesses without a token
    Then the API answers 401

  Scenario: Owners are isolated
    Given Owner A has a Business and a Run
    When Owner B requests Owner A's Business, Run or Brief by id
    Then the API answers 404

  Scenario: Demo fallback
    Given AUTH_DISABLED_DEMO=1
    When I call a protected route without a token
    Then the request runs as the seeded demo Owner
