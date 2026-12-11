# ADR 008: A staging automatikus, a prod pull requesttel frissül

**Döntés:** minden `main` commit után a CI új image-et épít, és a staging overlay címkéjét átírja a Gitben. Prodra
a `promote-to-prod` workflow egy pull requestet nyit a prod címke átírásával; az összefésülés után az Argo CD telepít.

**Indok:** a prod kiadás tudatos döntés kell legyen, de ne legyen kézi telepítés. A PR kapu biztosít egy
ellenőrzési és jóváhagyási pontot, és a Git-történetben látszik, ki mit adott ki.

**Következmény:** a workflow által nyitott PR-on a GitHub nem indítja el magától az ellenőrzéseket, a „Approve
workflows to run" gombbal kell engedélyezni. A visszavonás ugyanígy `git revert`. Az összefésülés új CI futást és
a staging címke frissítését is elindítja, tehát a staging és a prod egy ideig eltérő verziót futtathat.
