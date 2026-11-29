# 紹介文の下書き（TAさんが自分のアカウントで投稿する用）

投稿前のチェック:
- 各コミュニティのルールを読む（自己宣伝OKの曜日・スレッドがあるか）
- 自分が運営者であること、アフィリエイトリンクがあることを必ず書く（下書きに入れてあります）
- 同じ文を複数の場所に一度に貼らない（スパム判定されやすい）。1か所ずつ、反応を見てから
- コメントには本人が返信する（質問に答えると評価が上がる）

---

## 1. Indie Hackers（https://www.indiehackers.com/ → Submit a Post）

**Title:** I check 7 newsletter platforms' pricing pages every week and publish the numbers (free CSV)

**Body:**
I kept seeing "X is cheaper than Y" claims about newsletter platforms with no date and no source, so I built a small site that reads Kit, beehiiv, MailerLite, Ghost(Pro), Substack, systeme.io and Buttondown's own pricing pages every week, at every list size their sliders offer, yearly and monthly.

- Cost calculator (enter list size + paid subscribers): https://diveman4.github.io/newsletter-cost-lab/
- All prices as a CSV/JSON, free to reuse with credit: https://diveman4.github.io/newsletter-cost-lab/newsletter-pricing-data.html
- Every price change gets a dated entry in a public change log.

A few things the data shows (prices checked 2026-11-28):
- At 10,000 subscribers, Kit's free plan still covers you ($0), while beehiiv Lite is $119/mo billed yearly.
- At 25,000+ contacts, systeme.io Unlimited ($80.83/mo yearly) is the cheapest flat price in the data.
- beehiiv's pricing page showed no coupon code; paying yearly saves more over a year than its partner-referral discount.

Disclosure: I run the site, and links to Kit, beehiiv and systeme.io are affiliate links (marked with *). The tables are sorted purely by price.

What would make this more useful for you — more platforms, or different list sizes?

---

## 2. Reddit（r/Newsletters など。自己宣伝スレッドがあればそこへ）

**Title:** I made a free calculator that compares newsletter platform costs at your list size (prices checked weekly)

**Body:**
Choosing between Kit, beehiiv, MailerLite, Ghost, Substack etc. I got tired of comparison posts with outdated prices, so I made a calculator that uses prices read straight from each vendor's pricing page, re-checked weekly, with a public change log.

You enter your list size (and paid subscribers if you charge), and it shows the cheapest plan on each platform, including Substack's 10% and card fees.

https://diveman4.github.io/newsletter-cost-lab/

The raw prices are also downloadable as CSV if you want to do your own maths. Disclosure: I run it and some links are affiliate links (marked *), but the ranking is purely by price. Happy to add platforms people ask for.

---

## 3. Hacker News（Show HN。https://news.ycombinator.com/submit）

**Title:** Show HN: Newsletter platform pricing, re-checked weekly, with a CSV of every tier

**URL:** https://diveman4.github.io/newsletter-cost-lab/newsletter-pricing-data.html

**最初のコメント（本人が投稿）:**
I built this because pricing comparisons for newsletter tools are usually undated. Every week the site re-reads 7 vendors' pricing sliders (yearly and monthly) and regenerates a static site and a CSV from one JSON file; changes go into a dated log. Built with a small Python script and GitHub Pages. Disclosure: some links are affiliate links, marked with *. Feedback on the data format welcome.
