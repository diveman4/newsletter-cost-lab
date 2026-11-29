# 外部への紹介：下書きと手順（TAさんが自分のアカウントで行う）

方針（2026-11-29）：紹介するのは「ニュースレターを書く人のための道具とデータ」。アフィリエイトサイトの作り方・収益・手法の話はしない（同業者にまねされないため）。

優先順位：1. Reddit → 2. 記事の書き手へのデータ引用のお願い → 3. Hacker News。Indie Hackers は同業者が多いので後回し。

共通ルール：
- 運営者本人であること、アフィリエイトリンクがあること（*印）を必ず書く
- 同じ文を何か所にも一度に貼らない。1か所ずつ、数日あけて
- 投稿後1〜2日はコメントに返信する（英語の返信案は Claude に頼めば作ります）
- 数字は投稿する日の最新値に合わせる（Claude に頼めば data/platforms.json と照合します）

---

## 1. Reddit

### 準備（登録後1〜2週間）
- 新しいアカウントでいきなりリンクを貼ると、自動で削除されたり、宣伝目的とみなされたりしやすい
- まず r/Newsletters、r/Substack、r/Emailmarketing などで、料金や乗り換えの質問に、リンクなしで具体的に答える（数字はサイトのデータが使える）。コメントで評価（karma）を少し貯める
- 各サブレディットの右側（またはAbout）にあるルールを読み、自己宣伝が禁止か、決まった曜日・スレッドだけOKかを確認する
- 目安：宣伝は全体の1割以下。9割は役に立つコメント

### A. 質問への回答テンプレート（「どれが安い？」系の質問を見つけたとき）
数字は投稿日に Claude に確認してもらうこと。

> At your size it mostly comes down to whether you'll charge readers. For a free newsletter at [N] subscribers, billed yearly: [Platform A] is $[x]/mo, [Platform B] is $[y]/mo, and Kit's free plan covers up to 10,000 subscribers. If you charge, Substack is $0 upfront but takes 10% of revenue, which overtakes a flat plan fairly quickly.
>
> I keep a calculator with prices re-checked weekly against each vendor's pricing page, if you want to plug in your own numbers: https://diveman4.github.io/newsletter-cost-lab/ (I run it; a few links are affiliate links, marked *).

### B. 単独の投稿（ルールでOKな場所・曜日だけ）
**Title:** Free calculator: what each newsletter platform costs at your list size (prices re-checked weekly)

**Body:**
I kept finding platform comparisons with prices that were a year out of date, so I made a calculator that uses prices read straight from each vendor's pricing page (Kit, beehiiv, MailerLite, Ghost(Pro), Substack, systeme.io, Buttondown), re-checked every week, with a dated change log.

Enter your list size, and paid subscribers if you charge, and it shows the cheapest plan on each platform, including Substack's 10% and card fees: https://diveman4.github.io/newsletter-cost-lab/

The raw prices are also a free CSV if you'd rather do your own maths. Disclosure: I run it, and some links are affiliate links (marked *), but the order is purely by price. If a platform you use is missing, tell me and I'll add it.

### C. r/Substack 向け（Substackの手数料の話題が出たとき）
> Rough rule: Substack's 10% (plus card fees) is cheaper than a flat-price platform until your paid revenue gets past the point where 10% equals that platform's monthly plan. I made a break-even calculator for exactly this: https://diveman4.github.io/newsletter-cost-lab/substack-fees.html (I run it; some links are affiliate links, marked *).

---

## 2. 記事の書き手へのデータ引用のお願い（メールまたは問い合わせフォーム）

送る相手：ニュースレター運営のノウハウや、配信サービスの比較記事を書いている個人ブロガー・ニュースレター運営者。サービス提供会社のブログ（beehiiv公式など）は対象外。
1週間に3〜5件まで。同じ人に2回送らない。

**Subject:** Updated pricing data for your [記事タイトル] post

**Body:**
Hi [名前],

I enjoyed your post "[記事タイトル]". I noticed it lists [Platform]'s price as [記事の値]; [Platform]'s pricing page currently shows [現在の値] (checked [日付]).

I keep a free dataset of newsletter platform prices (Kit, beehiiv, MailerLite, Ghost(Pro), Substack, systeme.io, Buttondown) re-checked every week against each vendor's pricing page, with a dated change log:
https://diveman4.github.io/newsletter-cost-lab/newsletter-pricing-data.html

You're welcome to use it with a link as the source, if it's useful for keeping the post current. No reply needed if not.

Thanks,
[TAさんの名前]

ポイント：記事の古い数字を具体的に1つ指摘すると、ただのリンク依頼より返事が来やすい。指摘する数字は送る前に Claude に照合してもらう。

### 候補（2026-11-29 に検索で見つけた記事。連絡先は各サイトでTAさんが確認）
- https://dev.to/pickuma/ghost-vs-beehiiv-vs-substack-picking-a-newsletter-platform-in-2026-m1j
- https://dev.to/onsen/beehiiv-alternatives-competitors-2026-42lo
- https://dev.to/tobydowns/best-newsletter-platform-for-nz-creators-in-2026-4hb1
- https://glukhov.org/web-infrastructure/newsletters/best-newsletter-platforms/
- https://www.wearefounders.uk/best-newsletter-platforms-for-founders/

dev.to の記事には、メールの代わりに記事へのコメントで同じ内容を伝える方法もある。

---

## 3. Hacker News（Show HN。https://news.ycombinator.com/submit）

**Title:** Show HN: Newsletter platform prices, re-checked weekly, as a free CSV

**URL:** https://diveman4.github.io/newsletter-cost-lab/newsletter-pricing-data.html

**最初のコメント（本人が投稿）:**
Pricing comparisons for newsletter tools are usually undated, so I keep one dataset that's re-read from 7 vendors' pricing pages every week (yearly and monthly, every list-size step their sliders offer) and publish it as CSV/JSON with a dated change log. The calculator on the same site uses the same file. Disclosure: some links are affiliate links, marked with *. Feedback on the data format welcome.

注意：投票のお願いは禁止。投稿したら、数時間はコメントに返信できる時間帯に出す（米国の朝、日本時間の夜10時〜深夜1時ごろ）。
