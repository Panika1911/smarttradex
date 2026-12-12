@echo off
REM SmartTradeX web app (Windows). Needs Node.js 18 or newer.
cd /d %~dp0apps\web
if not exist node_modules npm install
if not exist .env.local copy .env.example .env.local
npm run dev
