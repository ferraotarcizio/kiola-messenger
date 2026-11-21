/**
 * Development-only test user credentials.
 *
 * Used exclusively by the "Users Tests" debug panel on the login screen to
 * speed up manual testing. This file MUST NOT be used outside development:
 * it contains plaintext passwords and is only imported by components that
 * are gated behind `process.env.NODE_ENV !== "production"`.
 */

export interface TestUser {
  name: string;
  role: string;
  email: string;
  password: string;
}

export const TEST_USERS: TestUser[] = [
  {
    name: "Tarcízio Ferrão",
    role: "admin_major",
    email: "ferraotarcizio@gmail.com",
    password: "123@456",
  },
  {
    name: "Marcos Augusto",
    role: "admin",
    email: "instituition1@gmail.com",
    password: "instituition1@",
  },
  {
    name: "Abilio Zeca",
    role: "operator",
    email: "operator1@gmail.com",
    password: "operator1@",
  },
  {
    name: "Mario Albino",
    role: "admin",
    email: "instituition2@gmail.com",
    password: "instituition2@",
  },
  {
    name: "Adelino Zeca",
    role: "operator",
    email: "operator2@gmail.com",
    password: "operator2@",
  },
  {
    name: "Marta Bernardo",
    role: "operator",
    email: "operator3@gmail.com",
    password: "operator3@",
  },
    {
    name: "Joana Arlindo",
    role: "operator",
    email: "operator4@gmail.com",
    password: "operator4@",
  },
];
