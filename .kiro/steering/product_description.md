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
