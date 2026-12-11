import { createServer } from 'node:http'
import { readFile } from 'node:fs/promises'

const legacy = new Map([
  ['/candidate.html', 'text/html'], ['/recruiter.html', 'text/html'], ['/candidate.js', 'text/javascript'],
  ['/recruiter.js', 'text/javascript'], ['/styles.css', 'text/css'],
])

createServer(async (request, response) => {
  const path = new URL(request.url, 'http://127.0.0.1').pathname
  if (path === '/recruiter/sessions') {
    const auth = request.headers.authorization === 'Bearer synthetic-proxy-test'
    response.writeHead(auth ? 200 : 401, { 'Content-Type': 'application/json' }).end(auth ? '[]' : '{}')
    return
  }
  if (legacy.has(path)) {
    const html = await readFile(new URL('../../frontend_html' + path, import.meta.url))
    response.writeHead(200, { 'Content-Type': legacy.get(path) }).end(html)
    return
  }
  response.writeHead(404).end()
}).listen(4175, '127.0.0.1')
