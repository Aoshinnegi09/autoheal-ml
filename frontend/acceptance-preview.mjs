// Use the built client and the same proxy routes as development, on isolated ports.
import { preview } from "vite";

const server = await preview({
	preview: {
		host: "127.0.0.1",
		strictPort: true,
		port: 15173,
		proxy: {
			"^/(api/v1|health)/": {
				target: "http://127.0.0.1:18000",
				changeOrigin: false,
			},
		},
	},
});
process.stdin.resume();
process.stdin.on("end", async () => {
	await server.close();
});
