/**
 * The demo accounts of Kiola Messenger, for the "Test users" panel of the login screen.
 *
 * They are the accounts that `backend/scripts/seed_demo.py` creates: a platform administrator and
 * three demo institutions (health, agriculture, education), each with an administrator and two
 * operators that share one password. The passwords are demo passwords on purpose: they protect
 * nothing but demo data. Never put the email or the password of a real person here.
 *
 * The panel that reads this file is hidden when `process.env.NODE_ENV` is `production`.
 */
export interface TestUser {
  name: string;
  role: string;
  email: string;
  password: string;
}

/** The domain of every demo email. A test keeps this file free of any other address. */
export const DEMO_EMAIL_DOMAIN = "@kiola.demo";

/** One demo institution: the sector is the start of its emails, and the password is shared. */
function institutionUsers(
  sector: string,
  label: string,
  password: string,
): TestUser[] {
  return [
    {
      name: `${label} Admin`,
      role: "admin",
      email: `${sector}.admin${DEMO_EMAIL_DOMAIN}`,
      password,
    },
    {
      name: `${label} Operator 1`,
      role: "operator",
      email: `${sector}.operator1${DEMO_EMAIL_DOMAIN}`,
      password,
    },
    {
      name: `${label} Operator 2`,
      role: "operator",
      email: `${sector}.operator2${DEMO_EMAIL_DOMAIN}`,
      password,
    },
  ];
}

export const TEST_USERS: TestUser[] = [
  {
    name: "Demo Platform Admin",
    role: "admin_major",
    email: `platform${DEMO_EMAIL_DOMAIN}`,
    password: "Platform@Demo26",
  },
  ...institutionUsers("health", "Health", "Health@Demo26"),
  ...institutionUsers("agriculture", "Agriculture", "Agriculture@Demo26"),
  ...institutionUsers("education", "Education", "Education@Demo26"),
];
