/** PM2 config for InfoRoot-Bots (production) */
module.exports = {
  apps: [
    {
      name: "inforoot-bots",
      cwd: "/var/www/inforoot-bots",
      script: ".venv/bin/python",
      args: "-m uvicorn app:app --host 0.0.0.0 --port 8000",
      interpreter: "none",
      env: {
        NODE_ENV: "production",
        DATABASE_URL: process.env.DATABASE_URL || "",
      },
      max_restarts: 10,
      min_uptime: "10s",
      autorestart: true,
    },
  ],
};
