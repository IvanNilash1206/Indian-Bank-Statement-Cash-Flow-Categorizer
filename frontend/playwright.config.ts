import {defineConfig} from '@playwright/test';
export default defineConfig({testDir:'./tests',timeout:60000,workers:1,use:{baseURL:process.env.UI_BASE_URL||'http://127.0.0.1:5174',channel:'msedge',headless:true,screenshot:'only-on-failure',trace:'retain-on-failure'},reporter:'list'});
