// The Railway settings of the web service (Infrastructure as Code). Railway does not read this file when it
// deploys: after a change, run `railway config plan`, then `railway config apply`, from the repository root.
// Only the web service is managed here (a partial): the Postgres database is left as it is. Every variable of the
// service must be listed, because the ones left out are deleted; secrets (and the sender's address) say
// preserve(): their values are set in Railway itself and never written to Git.
import { defineRailway, github, preserve, project, service } from "railway/iac";

export const partial = "web";

export default defineRailway(() => {
  const web = service("web", {
    // deploys every push to web-app, but only after the GitHub Actions checks pass (checkSuites)
    source: github("Fares-Ayman-1/AI-Physical-Therapy-CV", { branch: "web-app", checkSuites: true }),
    build: {
      builder: "DOCKERFILE",
      dockerfilePath: "Dockerfile",
      // a push that changes none of these (designs, models, notes) does not redeploy
      watchPatterns: ["backend/**", "frontend/**", "design/tokens/**", "prototype/exercises/**", "Dockerfile",
        ".dockerignore"],
    },
    deploy: {
      preDeployCommand: ["python scripts/release.py"], // migrations and reference data, before any traffic
      healthcheckPath: "/api/v1/health", // checks the database too; a version that fails never gets traffic
      healthcheckTimeout: 120,
      numReplicas: 1, // one process: the daily alert job and the rate-limit counters live in it
      restartPolicyMaxRetries: 5, // restart on failure (Railway's default policy), at most 5 times
    },
    env: {
      ENVIRONMENT: "production",
      APP_URL: "https://web-production-bafc1422.up.railway.app",
      DATABASE_URL: preserve(), // ${{Postgres.DATABASE_URL}}
      JWT_SECRET: preserve(),
      EMAIL_BACKEND: "gmail",
      EMAIL_FROM: preserve(),
      GMAIL_CLIENT_ID: preserve(),
      GMAIL_CLIENT_SECRET: preserve(),
      GMAIL_REFRESH_TOKEN: preserve(),
      CLIENT_IP_HEADER: "X-Real-IP", // set by Railway's edge on every request; visitors' copies are replaced
      BREACHED_PASSWORD_CHECK: "true",
      ENABLE_SCHEDULER: "true",
    },
  });
  return project("ai-physical-therapy", { resources: [web] });
});
