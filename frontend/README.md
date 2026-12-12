# RivalBite frontend

From this directory, run `npm install` and `npm run dev`. The default API URL is
`http://localhost:8000`. To use a different URL, copy `.env.example` to
`.env.local` and set `VITE_API_URL`.

For the fixture preview, set `VITE_MOCK=1` in `.env.local` before starting Vite.
Sign up with sample credentials or log in as `preview@example.com` with
`preview123`. For the extraction preview, enter Eastern Oven, select Johar Town,
and add `https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town`. Review
the extracted Basket prices, leave any other items blank, save, discover
Competitors, and start a Run. The preview
uses fixture data and browser storage. Use sample credentials only.

The Competitor Set shows up to five suggested restaurants in the fixture preview.
Remove or exclude a suggestion to free a slot. Use a Foodpanda URL, or choose
**Add without Foodpanda** and enter prices for any Basket Items you know.
Manual prices are labeled as Owner-entered in the fixture Brief. The live API
currently supports Foodpanda Competitors through its existing contract.

Run `npm run build` to type-check and build the app.
