# Reads as AI (2026-12)

Readers have seen enough generated text that some wording now tells them who wrote it, whatever the content. This list is about that reader, so it ages: add what readers start to notice, drop what they stop noticing, and keep the date current.

`brief` passes it to the writer as words to avoid; `review` checks for them once the content is right. When one turns up, rewrite the sentence plainly; swapping in a synonym keeps the same shape and the same tell.

## 中文

**把思考说成物理动作**（翻译腔，见鸭哥《写作中的AI味是哪儿来的》，2026-04）：接住、锋利、击穿、拆解、收口、打穿、收紧、扛住、撑不住、不崩、不爆、落地。改成日常说法：收到、记下、不成立、站不住。

**形容词先替读者下结论，再接冒号**：「逻辑很清晰：」「原因很简单：」「问题很直接：」「结论很明确：」。删掉前半句，只留事实。

**抽象名词做主语、评价词收尾**：「工程上的现实比这些数字难看」这类「X 的 Y 比 Z 更 W」。换成具体的人、动作、对象做主语。

**有稳定译法的英文词夹在句子里**：context、state、cache、claim。术语还没统一的（prompt、embedding、harness）可以留。

**防御、免责的口气**：守住（底线、规则）、边界、边界感、兜底、不烧心、稳稳的、放心、别慌、先说结论、说白了、本质上、一句话总结、值得注意的是、需要指出的是、这一步很关键。

**先立一个没人说过的说法再推翻**：不是……而是……、并非……而是……、看似……实则……、不只是、不仅仅、不再只是、真正的 X 不是 Y。直接说判断，再给依据。lieflat 的两轮实测里这是最强的纯写作信号。

**翻译腔的四种句式**（lieflat 两轮实测都偏高）：中心名词前的修饰超过十五个字，或连用两个以上「的」；「当……时」起头的从句；「对于……来说」「就……而言」这类话题壳，后面的句子本来就以它为主语；相邻几段都用「然而，」「因此，」「此外，」开头。拆成两个分句，或删掉壳子。

**同一个东西换着说法叫**：一段里把同一个对象轮流叫成几个近义词。统一回第一次用的那个词。lieflat 注明这一条只有一个模型的一轮判读，证据比其余几条弱一档。

**相邻句同一副骨架**：连续两三句的成分顺序、逗号位置、收尾都一样。合并、拆分或换语序，改掉其中一句。叙事里先后发生的几件事、清单和刻意的排比不算。

**顿号罗列过密**：一个分句里两个以上顿号，连起三项以上。能概括就概括；必须列全时改其中一项的句法。法规条目、配置清单和列表内部不算。

**破折号连用**：按密度排先后，每千字两个以上优先处理。它在不同模型之间差别很大，有的模型比人用得还少，所以不能凭它断定是谁写的。

**套话**：无缝、全新、焕新、重磅、极致、一站式、颗粒度、对齐、沉淀、链路、心智。

## 不算 AI 味的

lieflat 拿 270 对同一题目、同一批事实的文章做过配对比较，一边是人写的，一边是模型写的。下面这些在两边一样多，或者人写的更多，所以别把它们当成痕迹去改：

- 一、二、三式的序数小标题；
- 「这意味着」「这表明」式的复述；
- 用一句话引出一个列表；
- 句子和段落长短整齐；
- 首先、其次、总之；设问；
- 赋能、闭环、抓手。

这三个词在读者没被告知意思时仍然要改，理由是「读者没拿到的术语」，那是 review 的另一项检查。

## English

**Stock words**: delve, foster, leverage, robust, seamless, comprehensive, crucial, genuinely, "it's worth noting", "importantly".

**Framing moves**: "This isn't about X. It's about Y.", "X, not Y" setting up an alternative nobody raised, "Question? Answer.", "Bottom line:", "In short:", "The simplest mental model is:".

**Invented compound labels** and hyphen-stacked adjectives ("exact-head checks", "editorial-row layouts").

**Saying what won't happen** or what stays unchanged, when nobody asked.

Sources: Wikipedia, *Signs of AI writing*; OpenAI's GPT-6 prompting guide (the "slop" paragraph); 鸭哥，《写作中的AI味是哪儿来的》<https://yage.ai/share/ai-chinese-translationese-20260418.html>; lieflat-less-ai-tone, whose rules were measured on 629 texts and then on 270 pairs written on the same topic from the same facts <https://github.com/larashero3-dotcom/lieflat-less-ai-tone>.
