# Changelog

## [2.31.0](https://github.com/exa-labs/exa-py/compare/v2.30.0...v2.31.0) (2026-12-18)


### Features

* add `browse` support to Agent run creation and cost details ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))
* add access to undeclared search response fields through `model_extra` ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))
* add lenient response parsing for undocumented API response shapes ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))
* add URL monitor types and monitor run support ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))


### Bug Fixes

* fix `get_contents` tool errors to explain failed URL retrieval statuses ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))
* fix `Result.subpages` typing to return linked-page dictionaries ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))


### Documentation

* document `category` as a legacy search parameter ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))
* document `subpages` crawl limits for content requests ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))
* document cached content behavior when `max_age_hours` is omitted or positive ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))
* document nullable fields in structured summary JSON schemas ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))
* document search examples without `start_published_date` ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))
* document URL count and length limits for `get_contents` ([59914cb](https://github.com/exa-labs/exa-py/commit/59914cbae0cdf6550a90ede6e7e130b2e117a2a6))

## [2.30.0](https://github.com/exa-labs/exa-py/compare/v2.29.0...v2.30.0) (2026-12-02)


### Features

* add `decisions` search questions and typed answers ([8096582](https://github.com/exa-labs/exa-py/commit/8096582a1584c2ebda5cf22be7a094694772bd50))
* add `request_id` to search and contents responses ([8096582](https://github.com/exa-labs/exa-py/commit/8096582a1584c2ebda5cf22be7a094694772bd50))


### Bug Fixes

* align sync and async contents request bodies ([8096582](https://github.com/exa-labs/exa-py/commit/8096582a1584c2ebda5cf22be7a094694772bd50))
* fix cursor support for agent and monitor `list_all` and `get_all` methods ([8096582](https://github.com/exa-labs/exa-py/commit/8096582a1584c2ebda5cf22be7a094694772bd50))


### Documentation

* document `search()` replacements for deprecated contents helpers ([8096582](https://github.com/exa-labs/exa-py/commit/8096582a1584c2ebda5cf22be7a094694772bd50))
* document `UnknownEntity` handling for unsupported entity types ([8096582](https://github.com/exa-labs/exa-py/commit/8096582a1584c2ebda5cf22be7a094694772bd50))
* document deprecated approximate `include_text` and `exclude_text` filters ([8096582](https://github.com/exa-labs/exa-py/commit/8096582a1584c2ebda5cf22be7a094694772bd50))
* document pagination limits and defaults for agents and Websets ([8096582](https://github.com/exa-labs/exa-py/commit/8096582a1584c2ebda5cf22be7a094694772bd50))
* document stream connection release on completed and interrupted iteration ([8096582](https://github.com/exa-labs/exa-py/commit/8096582a1584c2ebda5cf22be7a094694772bd50))

## [2.29.0](https://github.com/exa-labs/exa-py/compare/v2.28.0...v2.29.0) (2026-11-18)


### Features

* add `base_url` configuration and deprecate `AsyncExa.api_base` ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))
* add `cost_dollars` to `WebsetSearch` responses ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))
* add `ExaBaseModel` to `exa_py.websets.core` exports ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))
* add `use_exa="required"` and async OpenAI support to `wrap` ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))


### Bug Fixes

* fix `AsyncExa.wrap` handling for asynchronous OpenAI clients ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))
* fix async Websets iterators to yield events, imports, and monitors ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))
* fix callable `api_key` validation and async timeout handling ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))
* fix summary schema conversion in `stream_search` ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))
* raise `ValueError` for API errors during streamed answers and searches ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))


### Documentation

* document cached fallback behavior for `max_age_hours` ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))
* document live content behavior for `max_age_hours=0` ([43ab08f](https://github.com/exa-labs/exa-py/commit/43ab08f480c4a6998c89e3e8e47c0d5b4f31b7ad))

## [2.28.0](https://github.com/exa-labs/exa-py/compare/v2.27.0...v2.28.0) (2026-11-06)


### Features

* add `exclude` to `CreateWebhookParameters` for global exclusion sources ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))
* add `list_all` and `get_all` pagination helpers for webset events, imports, and monitors ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))
* add `recall` options to webset search creation parameters ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))
* add `title` options to webhook create and update parameters ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))
* add nested search parameters and a `search` option to `websets.preview` ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))
* omit absent fields from Result string output ([8ca7b44](https://github.com/exa-labs/exa-py/commit/8ca7b446a18f3c6db52327c5544e868ca628d599))


### Bug Fixes

* add `exclude` to `CreateWebhookParameters` for global Webset source exclusions ([31fa7b6](https://github.com/exa-labs/exa-py/commit/31fa7b6c710ca8a1abf2f0faaba3f3d327a93b72))
* add `recall` to Webset search creation parameters ([31fa7b6](https://github.com/exa-labs/exa-py/commit/31fa7b6c710ca8a1abf2f0faaba3f3d327a93b72))
* add `title` to `CreateWebhookParameters` and `UpdateWebhookParameters` ([31fa7b6](https://github.com/exa-labs/exa-py/commit/31fa7b6c710ca8a1abf2f0faaba3f3d327a93b72))
* add nested search parameters and a `search` option to `WebsetsClient.preview` ([31fa7b6](https://github.com/exa-labs/exa-py/commit/31fa7b6c710ca8a1abf2f0faaba3f3d327a93b72))
* allow `GroundingEntry.content` to contain any JSON value ([31fa7b6](https://github.com/exa-labs/exa-py/commit/31fa7b6c710ca8a1abf2f0faaba3f3d327a93b72))
* fix `GroundingEntry.content` to accept any JSON value ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))
* fix `Result` string output to omit unavailable text and summaries ([8ca7b44](https://github.com/exa-labs/exa-py/commit/8ca7b446a18f3c6db52327c5544e868ca628d599))
* fix JSON Schema inlining for `$ref` fields with annotations or constraints ([31fa7b6](https://github.com/exa-labs/exa-py/commit/31fa7b6c710ca8a1abf2f0faaba3f3d327a93b72))
* fix JSON schema inlining for referenced definitions with sibling constraints ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))


### Documentation

* document `Result.highlight_scores` as a legacy field no longer returned by the API ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))
* document `Result.score` as a legacy field absent from current search results ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))
* document `score` as a legacy field that is absent from current search results ([31fa7b6](https://github.com/exa-labs/exa-py/commit/31fa7b6c710ca8a1abf2f0faaba3f3d327a93b72))
* document that `system_prompt` and `output_schema` exclude lite searches ([6083229](https://github.com/exa-labs/exa-py/commit/6083229aa5478defbe8108e4481015753435018d))
* document that `system_prompt` and `output_schema` exclude the `lite` search type ([31fa7b6](https://github.com/exa-labs/exa-py/commit/31fa7b6c710ca8a1abf2f0faaba3f3d327a93b72))

## [2.27.0](https://github.com/exa-labs/exa-py/compare/v2.26.0...v2.27.0) (2026-10-31)


### Features

* add `cost_dollars` to streaming answer and search responses ([2fca0ea](https://github.com/exa-labs/exa-py/commit/2fca0eadb0489e8148404845563f56b9815d935f))
* add forward-compatible handling for unknown response variants and enum values ([2fca0ea](https://github.com/exa-labs/exa-py/commit/2fca0eadb0489e8148404845563f56b9815d935f))
* deprecate `livecrawl` in favor of `max_age_hours` ([2fca0ea](https://github.com/exa-labs/exa-py/commit/2fca0eadb0489e8148404845563f56b9815d935f))
* preserve unknown `AgentRunStatus` and `AgentStopReason` values ([2fca0ea](https://github.com/exa-labs/exa-py/commit/2fca0eadb0489e8148404845563f56b9815d935f))
* response enums also accept unlisted strings and response unions include `Unknown*` models, so exhaustive type checks need a default case; `websets.events.get` returns `UnknownEvent` instead of raising `ValueError` ([2fca0ea](https://github.com/exa-labs/exa-py/commit/2fca0eadb0489e8148404845563f56b9815d935f))
* support JSON search responses in `stream_search` ([2fca0ea](https://github.com/exa-labs/exa-py/commit/2fca0eadb0489e8148404845563f56b9815d935f))


### Bug Fixes

* fix `AgentOutput` usage counts to accept fractional values ([2fca0ea](https://github.com/exa-labs/exa-py/commit/2fca0eadb0489e8148404845563f56b9815d935f))
* fix response models for unknown research plan outputs and fractional Agent usage ([2fca0ea](https://github.com/exa-labs/exa-py/commit/2fca0eadb0489e8148404845563f56b9815d935f))


### Documentation

* document the `AgentDataSourceProvider` provider reference ([2fca0ea](https://github.com/exa-labs/exa-py/commit/2fca0eadb0489e8148404845563f56b9815d935f))

## [2.26.0](https://github.com/exa-labs/exa-py/compare/v2.25.0...v2.26.0) (2026-10-19)


### Features

* accept any search type string, keeping known types for autocomplete ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))
* accept latitude and longitude in user_location ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))
* add request options and typed timeout errors ([#283](https://github.com/exa-labs/exa-py/issues/283)) ([9d599f8](https://github.com/exa-labs/exa-py/commit/9d599f8570647442a4ad83f30a3e2270266d9927))
* add the lite search type ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))
* report API warnings as ExaWarning and warn on deprecated options ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))
* return typed search warnings on responses and streams ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))
* show search notices to the model in the web search tools ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))


### Bug Fixes

* fail Research API calls at once with a retirement error ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))
* send filter_empty_results inside contents ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))
* stream and connect timeouts, query encoding, and AsyncExa typing and lifecycle ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))
* sync exa-py ([#278](https://github.com/exa-labs/exa-py/issues/278)) ([525e004](https://github.com/exa-labs/exa-py/commit/525e004f635d208b3c1d6bb73319473fa41b7a03))


### Documentation

* deprecate search subpages, extras rich links and code blocks, and summary max tokens ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))
* point deep-reasoning callers at deep or Exa Agent ([bcc2f8f](https://github.com/exa-labs/exa-py/commit/bcc2f8f7eae80f32ff0172bdbaef0427cfa21e91))

## [2.25.0](https://github.com/exa-labs/exa-py/compare/v2.24.0...v2.25.0) (2026-10-01)


### Features

* add raw search body overrides ([#275](https://github.com/exa-labs/exa-py/issues/275)) ([af58de6](https://github.com/exa-labs/exa-py/commit/af58de6d64bd9cf9110b70f6b6c442f84b440316))

## [2.24.0](https://github.com/exa-labs/exa-py/compare/v2.23.0...v2.24.0) (2026-09-30)


### Features

* add search objective and ask the model for it in the web_search tool ([#272](https://github.com/exa-labs/exa-py/issues/272)) ([c79b7b3](https://github.com/exa-labs/exa-py/commit/c79b7b3af70b549edc4f25a6761eedb977e55fb7))

## [2.23.0](https://github.com/exa-labs/exa-py/compare/v2.22.2...v2.23.0) (2026-09-24)


### Features

* **agent:** add ultra effort, maxDurationSeconds, and stop ([#270](https://github.com/exa-labs/exa-py/issues/270)) ([78d7679](https://github.com/exa-labs/exa-py/commit/78d76792b434c39f115b7a222c9af1dc6eab6cbb))

## [2.22.2](https://github.com/exa-labs/exa-py/compare/v2.22.1...v2.22.2) (2026-09-21)


### Bug Fixes

* **websets:** add missing enum values ([#267](https://github.com/exa-labs/exa-py/issues/267)) ([138f4ed](https://github.com/exa-labs/exa-py/commit/138f4ede484e98f1bbd68b08c138a098066dc985))

## [2.22.1](https://github.com/exa-labs/exa-py/compare/v2.22.0...v2.22.1) (2026-09-20)


### Bug Fixes

* update agent monitors to backtest API ([#266](https://github.com/exa-labs/exa-py/issues/266)) ([dd4e3b5](https://github.com/exa-labs/exa-py/commit/dd4e3b501c4c346d7c99dc81c6ca2bc75ab685a1))


### Documentation

* [exa-py] recommend relevance-sized highlights for AI context ([#262](https://github.com/exa-labs/exa-py/issues/262)) ([0e4f8bb](https://github.com/exa-labs/exa-py/commit/0e4f8bb3d5454500a09aec1ab6191397265d683b))

## [2.22.0](https://github.com/exa-labs/exa-py/compare/v2.21.0...v2.22.0) (2026-09-17)


### Features

* add snapshot_as_of option ([#263](https://github.com/exa-labs/exa-py/issues/263)) ([1de57c0](https://github.com/exa-labs/exa-py/commit/1de57c0effb2be3a6de5ee375b97998db97aa375))

## [2.21.0](https://github.com/exa-labs/exa-py/compare/v2.20.0...v2.21.0) (2026-09-03)


### Features

* add Dynamic Highlights (research preview) via betas param ([#257](https://github.com/exa-labs/exa-py/issues/257)) ([4b06d0e](https://github.com/exa-labs/exa-py/commit/4b06d0e9fd06eb3a85b01b2daf33c007cd55f615))

## [2.20.0](https://github.com/exa-labs/exa-py/compare/v2.19.0...v2.20.0) (2026-09-01)


### Features

* **helpers:** get_contents tool helper ([#258](https://github.com/exa-labs/exa-py/issues/258)) ([ebea259](https://github.com/exa-labs/exa-py/commit/ebea259eb195269cc0d6b4df99969437ada3fc3d))

## [2.19.0](https://github.com/exa-labs/exa-py/compare/v2.18.1...v2.19.0) (2026-08-27)


### Features

* **agent:** add graceful Agent run stopping ([76482f9](https://github.com/exa-labs/exa-py/commit/76482f9cb9c2903209c244b9e6ca23b345eabe58))
* OpenAI and Anthropic Web Search tool helpers ([#246](https://github.com/exa-labs/exa-py/issues/246)) ([f441bf2](https://github.com/exa-labs/exa-py/commit/f441bf2b7556d46c5d0c4a0401ae7432acaf7fd6))

## [2.18.1](https://github.com/exa-labs/exa-py/compare/v2.18.0...v2.18.1) (2026-08-14)


### Bug Fixes

* **agent:** treat monitor field type as the cell value type ([a4d0ce7](https://github.com/exa-labs/exa-py/commit/a4d0ce74e6a398692aa6ded8d43cb0183d5b1ffa))


### Documentation

* update agent guidelines for release-please ([#250](https://github.com/exa-labs/exa-py/issues/250)) ([87543a4](https://github.com/exa-labs/exa-py/commit/87543a416e00cbde47db50931b260e8337990ccb))

## [2.18.0](https://github.com/exa-labs/exa-py/compare/v2.17.0...v2.18.0) (2026-08-13)


### Features

* add Agent Monitors API support (exa.agent.monitors) ([#244](https://github.com/exa-labs/exa-py/issues/244)) ([a61b834](https://github.com/exa-labs/exa-py/commit/a61b834151d0a696c57fe576cffbce8e921aecd4))

## [2.17.0](https://github.com/exa-labs/exa-py/compare/v2.16.2...v2.17.0) (2026-08-06)


### Features

* **agent:** add max effort and budgets ([#240](https://github.com/exa-labs/exa-py/issues/240)) ([84d5aae](https://github.com/exa-labs/exa-py/commit/84d5aaed82a1406b389dbbe85762ad7accca251d))

## [2.16.2](https://github.com/exa-labs/exa-py/compare/v2.16.1...v2.16.2) (2026-07-27)


### Bug Fixes

* update Category values and accept str at runtime ([#237](https://github.com/exa-labs/exa-py/issues/237)) ([6677724](https://github.com/exa-labs/exa-py/commit/6677724b05d0f9a3ebdc89ffdf08d3500cf7c983))

## [2.16.1](https://github.com/exa-labs/exa-py/compare/v2.16.0...v2.16.1) (2026-07-08)


### Bug Fixes

* mark start_crawl_date and end_crawl_date as deprecated ([#229](https://github.com/exa-labs/exa-py/issues/229)) ([3d0514b](https://github.com/exa-labs/exa-py/commit/3d0514bb6c5ef8d23d854511784657bb7929fad3))

## [2.16.0](https://github.com/exa-labs/exa-py/compare/v2.15.0...v2.16.0) (2026-07-02)


### Miscellaneous Chores

* fix release-please baseline for v2.16.0 release ([#228](https://github.com/exa-labs/exa-py/issues/228)) ([5c5801a](https://github.com/exa-labs/exa-py/commit/5c5801aea18086a367e816b5178c9bbfb1e78147))

## [2.15.0](https://github.com/exa-labs/exa-py/compare/v2.14.0...v2.15.0) (2026-07-01)


### Features

* **agent:** add create_and_wait helper ([#225](https://github.com/exa-labs/exa-py/issues/225)) ([f52c5c6](https://github.com/exa-labs/exa-py/commit/f52c5c6185c39296b0a14819717648cb3c248938))
* **agent:** add Exa Connect data_sources support ([#222](https://github.com/exa-labs/exa-py/issues/222)) ([b7c57e8](https://github.com/exa-labs/exa-py/commit/b7c57e824be86d5208c6b09b0a17cd704717cc1e))

## [2.14.0](https://github.com/exa-labs/exa-py/compare/v2.13.2...v2.14.0) (2026-06-16)


### Features

* **agent:** remove beta header requirement ([#217](https://github.com/exa-labs/exa-py/issues/217)) ([bd8500a](https://github.com/exa-labs/exa-py/commit/bd8500a9b576ea99da6bdef95f88ebfc3606f748))
