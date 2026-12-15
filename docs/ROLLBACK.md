# Rolling back the redesign

The redesign was built so that going back never needs an emergency fix. Three independent levers, smallest first:

1. **A visitor can switch it off.** Every page has a *Switch to the classic look* link, and `?ui=classic` does the same (remembered per browser). `?ui=new` brings the new look back. The new look is layered over the previous one: it is only active while `<html data-ui="2">`, so classic mode is the previous markup and styles unchanged.
2. **Switch it off for everyone.** In `site/ui/boot.js` change `d.dataset.ui = … ? 'classic' : '2'` so the default is `'classic'`. One line, one PR, no data or pipeline changes. Translations are independent of the look and keep working.
3. **Revert the pull requests.** The work shipped as small pull requests, each reverts cleanly (`git revert -m 1 <merge commit>`). The tag `pre-redesign-baseline` marks `main` exactly as it was before any of it; `git diff pre-redesign-baseline -- site pipeline` shows everything that changed.

What the redesign touches: `site/ui/`, `site/i18n/`, `pipeline/world/index_cities.html`, `pipeline/world/city.html`, `site/ankara/index.html`, `site/directory.*`, and additive fields in the generated data (`descx`, city coordinates). Nothing it adds removes or renames an existing data field, so the classic look and any outside consumer of `atlas.json` keep working.
