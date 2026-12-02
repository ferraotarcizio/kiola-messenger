# Requirements Document

## Introduction

Today some links of the interface lead to pages that do not exist (`/forgot-password`, `/terms`, `/privacy`, `/tutorials`, `/contact`, the `#features` anchor, Institutions › Search and Billing in the dashboard menu), and an unknown address shows the plain default 404 of Next.js. This feature gives the product a front door and a finished edge: a public home page that says what Kiola does, real Terms and Privacy pages, a friendly "not found" page, and a clear, honest "Coming soon" mark on the features that are planned but not built yet. Nothing that is planned is hidden, so that no visitor thinks it was forgotten.

## Glossary

- **Home page**: the public page at `/{locale}` (`/pt` and `/en`).
- **Public menu**: the top bar of the home, login, register, Terms, Privacy and not-found pages.
- **Coming soon item**: a menu entry or a button for a feature that is planned and not built. It is visible, it is marked, and it does not navigate.
- **Product line**: "Turn one-way SMS announcements into two-way conversations, answered by AI using your approved documents."

## Requirements

### Requirement 1: The home page

**User Story:** As a visitor, I want to understand in 30 seconds what Kiola does, who it is for and why it matters.

#### Acceptance Criteria

1. THE path `/{locale}` SHALL show the home page, and the path `/` SHALL redirect to `/{locale}` (the locale is chosen as before), not to the login page.
2. THE home page SHALL show, in this order: the public menu, a hero with the product line as its title and a sentence that explains the mechanism ("Citizens reply by SMS. AI answers from your institution's approved documents. People step in when it matters."), two buttons (sign in, and register an institution), a section "Features" (`id="features"`) with six cards, a section "How it works" (`id="how-it-works"`) with three steps, and a footer with the copyright, Terms and Privacy.
3. THE six features SHALL be: campaign-aware two-way SMS, answers from the institution's own documents, people in the loop, communication insights, many institutions isolated on one platform, and SMS that works on any phone.
4. THE three steps SHALL be: send a campaign to a group, a citizen replies with a question, and the AI answers from the approved documents or hands the conversation to a person.
5. THE page SHALL be readable at 360 px and at 1920 px, in both languages, without horizontal scroll.
6. EVERY text SHALL come from the dictionaries, and the page SHALL have one `h1`.

### Requirement 2: The public menu

**User Story:** As a visitor, I want every link of the menu to work or to say that it is coming.

#### Acceptance Criteria

1. THE public menu SHALL have, in this order: Features (`#features` of the home page), How it works (`#how-it-works` of the home page), Source code (the GitHub repository, opened in a new tab with `rel="noopener noreferrer"`), Tutorials (a Coming soon item), and the highlighted action of the page (register, or sign in).
2. THE links to an anchor SHALL work from every public page: from a page other than the home page they SHALL lead to the home page at that anchor.
3. THE logo SHALL lead to the home page.

### Requirement 3: Coming soon

**User Story:** As an evaluator, I want to see what is planned, and see that it was left out on purpose.

#### Acceptance Criteria

1. THE following SHALL be Coming soon items: Tutorials (public menu), Institutions › Search and Billing › Revenue and Coupons (dashboard menu of the platform administrator).
2. A Coming soon item SHALL be shown with a small label ("Soon" or "Em breve"), SHALL NOT be a link, SHALL have `aria-disabled="true"`, and its accessible name SHALL say that it is coming soon.
3. THE button "Forgot my password" SHALL stay on the login page and, when activated, SHALL open a dialog that says that password reset by email is coming soon and that the administrator of the institution can help. It SHALL NOT navigate.
4. NO link of the interface SHALL lead to a page that does not exist. A test SHALL compare the paths of the menus with the pages of `app/[lang]`.

### Requirement 4: Terms and Privacy

**User Story:** As a user, I want to read the rules and what happens to my data.

#### Acceptance Criteria

1. THE paths `/{locale}/terms` and `/{locale}/privacy` SHALL show a page with the public menu, a title, the date of the last update, numbered sections and the footer.
2. THE Terms SHALL cover: what the service is, who may use it, the accounts, acceptable use, the answers of the AI (they may be wrong, a person can take over), availability, and changes. THE Privacy page SHALL cover: what is collected (account data, the phone numbers and the messages that an institution loads or receives), why, where it is stored, who processes it (the AI model provider that the institution chooses), how long it is kept, the rights of the person, and how to ask.
3. BOTH SHALL say that this version is a prototype built for the Kiroween hackathon, and SHALL NOT claim a legal review.
4. THE links "Terms" and "Privacy" of the registration form and of the dashboard footer SHALL lead to these pages.

### Requirement 5: Page not found

**User Story:** As a visitor who follows a wrong address, I want to know what happened and where to go.

#### Acceptance Criteria

1. AN address that matches no page SHALL answer with the status 404 and show the not-found page inside the layout of its language. An address with a locale that does not exist SHALL be sent to the chosen locale first and then show it.
2. THE page SHALL have a ghost icon, a title ("This page has vanished"), a line with a light touch ("Like a ghost at midnight. Your conversations are still safe."), the product line, and two buttons: go to the home page and sign in.
3. THE page SHALL use the public menu and SHALL be in the language of the address.

### Requirement 6: The Roadmap is not forgotten

**User Story:** As the author, I want the planned work to be visible to the evaluators.

#### Acceptance Criteria

1. THE list of the Coming soon items SHALL be written once, in the code, as the names of the items. A test SHALL fail when an item that has no page is not marked as Coming soon.
2. THE README and the project description SHALL list the same items under "Roadmap" (written when those texts are written).

### Requirement 7: Quality

**User Story:** As a developer, I want the change to be safe to merge.

#### Acceptance Criteria

1. THE dictionaries SHALL stay in step in both languages, and no text SHALL be written in a component (the existing tests of both rules SHALL pass).
2. THERE SHALL be tests for: the redirect of `/`, the public menu links and their anchors, the Coming soon items (no link, label, accessible name), the forgot-password dialog, the home page content, the legal pages, and the not-found page.
3. `tsc`, `eslint`, `vitest run` and `next build` SHALL pass, and the pages SHALL be checked in a real browser (status codes, redirects, no horizontal scroll at 360 px and 1920 px).
