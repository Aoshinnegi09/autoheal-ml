import { resolve } from "node:path";
import tailwind from "@tailwindcss/vite";
import { defineConfig } from "vitest/config";

const proxy = {
	"^/(api/v1|health)/": {
		target: "http://127.0.0.1:8000",
		changeOrigin: false,
	},
};
const headers = {
	"X-Content-Type-Options": "nosniff",
	"Referrer-Policy": "no-referrer",
	"X-Frame-Options": "DENY",
	"Permissions-Policy": "camera=(), microphone=(), geolocation=()",
};
const server = {
	headers,
	fs: {
		allow: [
			resolve("."),
			resolve("../docs/monitoring-results.json"),
			resolve("../docs/release-results-v1.json"),
		],
		deny: [
			"**/.tools/**",
			"**/.env*",
			"**/.git/**",
			"**/*.{crt,pem}",
			"**/.npmrc",
		],
	},
	host: "127.0.0.1",
	port: 5173,
	strictPort: true,
	proxy,
	cors: false as const,
};
export default defineConfig({
	plugins: [tailwind()],
	server,
	preview: {
		...server,
		headers: {
			...headers,
			"Content-Security-Policy":
				"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'none'",
		},
	},
	test: {
		environment: "jsdom",
		fileParallelism: false,
		maxWorkers: 1,
		include: ["src/**/*.test.ts*"],
	},
});
