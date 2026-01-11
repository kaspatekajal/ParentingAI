/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    return [
      {
        source: '/api/:path*',
        destination: 'http://localhost:8000/:path*',
      },
    ]
  },
  // Increase timeout for API routes (5 minutes for long-running negotiations)
  experimental: {
    proxyTimeout: 300000,
  },
}

module.exports = nextConfig
