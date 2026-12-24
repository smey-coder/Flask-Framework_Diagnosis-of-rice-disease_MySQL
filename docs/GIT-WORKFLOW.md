# Git and GitHub Workflow

## 1. Purpose
This guide defines a suggested team workflow for collaborating on the Rice Disease project. Adjust branch protection and permissions to match the repository settings.

## 2. Branch model

```text
main
  └── develop
       ├── feature/login
       ├── feature/diagnosis
       ├── feature/farm-management
       ├── feature/ai-detection
       └── fix/diagnosis-error
```

- `main`: stable, approved releases.
- `develop`: integration branch for completed features.
- `feature/*`: new features.
- `fix/*`: non-urgent bug fixes.
- `hotfix/*`: urgent production fixes, if the team uses this convention.

## 3. Start work

```bash
git switch develop
git pull origin develop
git switch -c feature/your-feature-name
```

## 4. Commit changes
Use clear, small commits.

```bash
git status
git add path/to/changed-file
git commit -m "feat(diagnosis): add symptom validation"
```

Suggested commit prefixes:
- `feat`: new feature
- `fix`: bug fix
- `docs`: documentation
- `refactor`: code restructuring without intended behavior change
- `test`: tests
- `chore`: maintenance

## 5. Push and open a Pull Request

```bash
git push -u origin feature/your-feature-name
```

Open a Pull Request from the feature branch into `develop` (unless the team specifies another target). Include:
- What changed
- Why it changed
- How it was tested
- Screenshots for UI changes
- Database migration notes, if applicable
- Related issue

## 6. Code review
Before merging, reviewers should check:
- Correctness and readability
- Authorization and validation
- Database safety
- Error handling and logging
- Tests
- Secrets and sensitive data
- Documentation updates

## 7. Update a feature branch
One possible merge-based approach:

```bash
git fetch origin
git switch feature/your-feature-name
git merge origin/develop
```

Resolve conflicts carefully, run tests, then push the updated branch. Follow the team's agreed merge or rebase policy.

## 8. Merge and release
- Merge reviewed feature PRs into `develop`.
- Test the integrated application.
- Create a release PR from `develop` to `main` when approved.
- Tag releases using the team's versioning policy.

## 9. Important rules
- Do not commit `.env`, passwords, API keys, private datasets, or user data.
- Do not force-push shared branches.
- Do not push directly to protected `main` or `develop` if PR review is required.
- Keep PRs focused and reasonably small.
- Never merge code that has not passed required checks.

## 10. Useful commands

```bash
git status
git branch
git branch -a
git fetch origin
git pull origin develop
git log --oneline --graph --decorate --all
git diff
git stash
```
