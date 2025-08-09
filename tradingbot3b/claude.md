Comprehensive Workflow for Autonomous Crypto Trading Bot Development

This workflow guides Claude Code through a structured, robust, and modular process to manage the complete development of the autonomous crypto trading bot project using DeepSeek R1 as the central analytical engine. It ensures exhaustive documentation, historical continuity, and persistent context understanding.

1. Purpose

This advanced workflow guarantees Claude Code maintains a clear, redundant, and structured history of all modifications related to the autonomous crypto trading bot, ensuring accessibility after restarts or cache clearing.

2. General Principles

Readability: Code should be easy to understand and maintain.

Testability: Modifications must be clearly verifiable through robust tests.

Maintainability: Facilitate future modifications and refactoring.

2.1 Fundamentals

Strictly match implementations with specifications.

Prefer functional programming, prioritizing clarity.

Avoid unnecessary classes unless specifically required.

Use immutable data structures for enhanced code reuse and readability.

Apply linting and typing tools rigorously.

2.2 Variable Scope

Minimize global variable usage within functions.

Define main structures globally only when absolutely necessary.

2.3 Modular Architecture

Clearly separate private and public APIs.

Define explicit boundaries between core logic and I/O.

Modularize functions with clear inputs, outputs, and dependencies.

3. Initial Agent Execution

IMPORTANT: Fully read the claude.md file.

Verify existence of develop-history/ directory; create if it doesn't exist.

Conduct an initial detailed analysis of the project.

Save a base schema:

scheme001-initial.md

Include in Base Schema:

Directory structure.

Relevant files.

Endpoints, URLs, key paths.

Explicit dependencies.

4. Change Cycles

Before Starting Changes:

Fully reread claude.md.

Load and review all .md files and schemas from develop-history/.

Conduct comprehensive analysis on impacts, dependencies, and potential side effects.

During Changes:

Follow structured logical planning.

Break complex tasks into validated sub-steps.

Review previous schemas to avoid redundancy.

Maintain intermediate modules clearly.

After Changes:

Create updated schema:

scheme[###]-changes-made.md

Clearly document structural changes, modifications, endpoints, and URLs.

Save schema in develop-history/.

5. Robust Testing

Implement thorough automatic and manual tests.

Explicitly document test results and necessary adjustments.

6. Change Cycle Documentation

Document each cycle clearly in Markdown:

develop-history/YYYY-MM-DD_HHMM-short-description.md

Required documentation format:

# Change Log: [YYYY-MM-DD HH:MM] - [short description]

## 1. Objective
- Brief description of goals.

## 2. Previous Review
- Historical references and decisions.

## 3. Changes Applied
- Detailed description of modifications.

## 4. Technical Implications
- Side effects and recommendations.

## 5. Testing
- Results from testing.

## 6. References
- Relevant documentation links.

## 7. Persistence Reminder
- Confirm review of `claude.md` and schemas.

7. Cycle Completion

Confirm updated schema creation.

Provide clear summary to the user, indicating schema and history locations.

Example user message:

"I've completed the requested changes. Detailed history is available at develop-history/YYYY-MM-DD_HHMM-description.md and updated schema at scheme###-description.md."

8. Persistence Upon Restarts

Completely reread claude.md.

Reload all historical schemas and logs.

Explicitly confirm to user that context loading is complete.

Example message after restart:

"I have fully reloaded claude.md and reviewed historical schemas. Ready to continue development."

9. Additional Best Practices

Avoid overwriting previous records or schemas.

Regularly update claude.md.

Prevent loops through detailed historical review.

10. Procedure for Context Loss

Before restart or cache clearing, persist explicitly the task of re-reading claude.md.

Create intermediate files clearly detailing:

Current state of ongoing changes.

Issues being addressed.

Specific references to historical files.

Immediately halt tasks upon detecting context loss.

Reread claude.md.

Chronologically review historical files.

Clearly communicate the situation, actions taken, and intermediate file locations to the user.

