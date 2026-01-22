---
name: dev-browser
description: Browser automation for QA verification. Use this skill to verify UI changes, test user-facing features, take screenshots, and validate frontend behavior during the QA phase.
---

# Dev Browser Skill for QA Verification

Browser automation for verifying UI changes and user-facing behavior during QA assessment. This skill integrates with the Phase 5 QA process to verify frontend functionality.

## When to Use This Skill

Use dev-browser when the feature being QA'd has:
- **UI components**: New buttons, forms, modals, pages
- **Visual changes**: Styling updates, layout changes
- **User interactions**: Click handlers, form submissions, navigation
- **Frontend state**: Data display, error messages, loading states

## When to Skip This Skill

Skip dev-browser verification when the feature:
- Is purely backend/API changes with no UI impact
- Is infrastructure/configuration only
- Is documentation or tooling changes
- Has no user-facing behavior to verify

**Important**: If the feature is not UI-based, clearly state: "Feature is not UI-based. Skipping browser verification." and proceed with the QA assessment without browser testing.

## Prerequisites

The dev-browser server must be running. Start it before verification:

```bash
"$HOME/.config/amp/skills/dev-browser/server.sh" &
```

Wait for the `Ready` message before proceeding.

## QA Verification Workflow

### 1. Assess QA-ability

Before any browser automation, determine if the feature is QAable:

```
Is this feature QAable via browser?
- Does it have UI changes? (buttons, forms, pages, etc.)
- Does it have user-facing behavior? (interactions, displays, etc.)
- Can we navigate to a URL to verify it?

If NO to all: Skip browser verification and proceed with other QA methods.
If YES to any: Continue with browser verification.
```

### 2. Plan Verification Steps

Create a verification checklist based on the acceptance criteria:

```markdown
## Verification Checklist
- [ ] Navigate to feature URL
- [ ] Verify UI elements are present
- [ ] Test user interactions
- [ ] Check expected behavior
- [ ] Take screenshot for evidence
```

### 3. Execute Browser Verification

Run small, focused scripts to verify each item:

```bash
cd "$HOME/.config/amp/skills/dev-browser" && npx tsx <<'EOF'
import { connect, waitForPageLoad } from "@/client.js";

const client = await connect();
const page = await client.page("qa-verification");
await page.setViewportSize({ width: 1280, height: 800 });

// Navigate to the feature
await page.goto("http://localhost:3000/feature-path");
await waitForPageLoad(page);

// Verify element exists
const element = await page.$(".feature-element");
console.log({ elementFound: !!element });

// Take screenshot for evidence
await page.screenshot({ path: "tmp/qa-verification.png" });

console.log({ url: page.url(), title: await page.title() });
await client.disconnect();
EOF
```

### 4. Record Findings

After verification, document the results:

```markdown
## QA Verification Results
- **Feature URL**: http://localhost:3000/path
- **Elements Verified**: [list of verified UI elements]
- **Interactions Tested**: [list of tested interactions]
- **Screenshots**: tmp/qa-verification.png
- **Status**: PASS / FAIL
- **Issues Found**: [list any issues]
```

## Common Verification Patterns

### Verify Element Presence

```typescript
const client = await connect();
const page = await client.page("qa");

await page.goto("http://localhost:3000/path");
await waitForPageLoad(page);

// Check if element exists
const button = await page.$("button.submit");
const form = await page.$("form.user-form");
const message = await page.$(".success-message");

console.log({
  buttonExists: !!button,
  formExists: !!form,
  messageExists: !!message,
});

await client.disconnect();
```

### Verify Text Content

```typescript
const text = await page.textContent(".feature-header");
console.log({ headerText: text });

// Check for expected content
const hasExpectedText = text?.includes("Expected Title");
console.log({ hasExpectedText });
```

### Test Click Interaction

```typescript
// Click a button and verify result
await page.click("button.submit");
await page.waitForSelector(".result-message");

const result = await page.textContent(".result-message");
console.log({ resultAfterClick: result });
```

### Test Form Submission

```typescript
// Fill and submit form
await page.fill("input[name='email']", "test@example.com");
await page.fill("input[name='password']", "testpassword");
await page.click("button[type='submit']");

// Wait for response
await page.waitForSelector(".success-message");
const success = await page.textContent(".success-message");
console.log({ formSubmitResult: success });
```

### Take Evidence Screenshots

```typescript
// Screenshot specific element
const element = await page.$(".feature-section");
await element?.screenshot({ path: "tmp/feature-section.png" });

// Full page screenshot
await page.screenshot({ path: "tmp/full-page.png", fullPage: true });
```

## Using ARIA Snapshots for Unknown Pages

When you don't know the exact selectors, use ARIA snapshots to discover elements:

```typescript
const snapshot = await client.getAISnapshot("qa");
console.log(snapshot);

// Find element by ref in snapshot
const element = await client.selectSnapshotRef("qa", "e5");
await element.click();
```

## Error Handling

If verification fails:

```typescript
try {
  await page.goto("http://localhost:3000/path");
  await waitForPageLoad(page);

  const element = await page.waitForSelector(".expected-element", { timeout: 5000 });
  console.log({ status: "PASS", elementFound: !!element });
} catch (error) {
  console.log({
    status: "FAIL",
    error: error.message,
    screenshot: "tmp/failure.png"
  });
  await page.screenshot({ path: "tmp/failure.png" });
}
```

## Integration with Phase 5 QA

This skill is invoked during Phase 5 QA assessment. The workflow:

1. **Phase 5 prompt** determines if feature is QAable
2. If QAable, **invoke dev-browser skill** for verification
3. **Execute verification scripts** for each acceptance criterion
4. **Document findings** with screenshots as evidence
5. If issues found, **convert to remediation PRD** and loop back to Phase 2
6. If all verifications pass, **mark feature COMPLETE**

## Output Format

After verification, output should include:

```
---QA_BROWSER_VERIFICATION_START---
QA_STATUS={PASS|FAIL|SKIPPED}
FEATURE_TYPE={UI|NON_UI}
ELEMENTS_VERIFIED={count}
INTERACTIONS_TESTED={count}
SCREENSHOTS_TAKEN={paths}
ISSUES_FOUND={count}
ISSUE_DETAILS={description if any}
---QA_BROWSER_VERIFICATION_END---
```

This machine-parseable format allows Phase 5 to process the results and determine next steps.

## Best Practices

1. **Start with assessment**: Always determine if feature is QAable first
2. **Small scripts**: One verification per script execution
3. **Take screenshots**: Visual evidence for every verification
4. **Document clearly**: Record what was tested and results
5. **Handle failures gracefully**: Screenshot and log on failure
6. **Skip when appropriate**: Non-UI features don't need browser testing
