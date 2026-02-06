/** PM2 config for InfoRoot-Bots (staging) */
module.exports = {
  apps: [
    {
      name: "inforoot-bots-stg",
      cwd: "/var/www/inforoot-bots-stg",
      script: ".venv/bin/python",
      args: "-m uvicorn app:app --host 0.0.0.0 --port 8001",
      interpreter: "none",
      env: {
        NODE_ENV: "staging",
        DATABASE_URL: process.env.DATABASE_URL || "",
      },
      max_restarts: 10,
      min_uptime: "10s",
      autorestart: true,
    },
  ],
};
