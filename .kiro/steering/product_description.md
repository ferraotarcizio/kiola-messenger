---
inclusion: always
---

# Kiola Messenger — Product Description

Kiola Messenger is a multi-tenant, AI-powered platform that turns one-way institutional SMS announcements into interactive, two-way conversations between governments/NGOs and citizens.

## Problem

Institutions (governments, NGOs) broadcast important information — healthcare, agriculture, education, public services, humanitarian initiatives — via bulk SMS, radio, websites, social media and call centres. These channels are one-directional or costly to scale: citizens cannot easily ask questions or get clarification, and institutions have no visibility into recurring concerns or information gaps.

## Solution

Through a centralised dashboard, institutions can:

- Create SMS campaigns and manage recipients
- Upload institution-approved documents as a trusted knowledge base per campaign/institution

Citizens can reply to a campaign SMS with a question. Kiola then:

1. Identifies the relevant institution and campaign (maintains campaign context)
2. Retrieves relevant information from that institution's authorised knowledge base using **Retrieval-Augmented Generation (RAG)**
3. Uses an **LLM** to generate a concise, context-aware SMS reply
4. **Escalates to a human operator** when a question cannot be answered reliably or requires professional judgement (human-in-the-loop)

## Key Differentiators

- **Campaign-aware two-way SMS** — not generic bulk messaging; replies stay tied to the originating campaign/institution context
- **Institution-controlled RAG** — knowledge retrieval restricted to each institution's authorised sources only (no cross-tenant leakage, no open-domain answers)
- **Human-in-the-loop escalation** — low-confidence or sensitive questions routed to human operators
- **Communication analytics** — institutions gain insight into recurring questions, unresolved concerns, and overall communication effectiveness
- **Multi-tenant architecture** — multiple institutions served on one platform, each isolated
- **SMS-first channel** — accessible without internet or smartphones, suited to low-connectivity populations

## Goal

Make institutional communication more responsive, accountable, and scalable, while keeping SMS as the familiar, widely-supported delivery channel.

==========================================================================================

## ## Project Finality

Kiola Messenger is being developed as an official submission to the **Kiroween Hackathon 2026**.

The primary objective is to build a complete, innovative, production-minded, and demonstrable product that maximizes its competitiveness across all five official judging criteria, each weighted equally at 20%.

**Kiro must consistently consider these criteria throughout project planning, architecture, implementation, testing, and refinement:**

1. **Potential Impact (20%)** — Solve a genuine communication problem for governments, NGOs, and citizens. Prioritize practical usefulness, accessibility, reliability, and real-world adoption potential.

2. **Technological Implementation (20%)** — Demonstrate deep, meaningful use of Kiro throughout development. Leverage its relevant features, including specs, steering files, hooks, and AI-assisted workflows. Make Kiro's contributions visible, intentional, and technically justified.

3. **Design (20%)** — Deliver a polished, intuitive, consistent, responsive, and professional product experience. The application must feel like a complete product rather than a technical prototype.

4. **Innovation/Idea (20%)** — Emphasize Kiola's distinctive combination of campaign-aware bidirectional SMS, institution-controlled RAG, multi-tenant isolation, human-in-the-loop escalation, and actionable communication analytics. Demonstrate how these capabilities meaningfully improve existing communication approaches.

5. **Presentation (20%)** — Ensure the product supports a compelling end-to-end demonstration. Core workflows must be functional, reliable, visually clear, and easy to explain in a demonstration video.

### Development Principles

- Prioritize features that directly strengthen the judging criteria.
- Build functional, integrated workflows rather than disconnected demonstrations.
- Maintain clean architecture, robust security, tenant isolation, and maintainable code.
- Ensure the main user journey can be demonstrated end-to-end, including SMS simulation when necessary.
- Use Kiro's capabilities strategically and preserve evidence of their meaningful contribution.
- Avoid unnecessary complexity, unfinished features, and functionality that does not improve the product's value.
- Treat accessibility, usability, and professional visual design as core requirements.
- Ensure the implementation meets the hackathon's theme and required-tool eligibility conditions.

**Ultimate Goal:** Deliver a compelling, functional, innovative, and professionally designed Kiola Messenger submission that demonstrates real-world impact, technical excellence, thoughtful Kiro integration, and a memorable product experience.

**Official judging criteria:** https://kiroween.devpost.com/rules
