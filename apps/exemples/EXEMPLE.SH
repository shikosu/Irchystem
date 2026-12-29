# EXEMPLE.SH : tout le shell du Terminal (rapport 31).  sh EXEMPLE.SH [PRENOM]
# Il travaille dans le dossier courant : il y cree EX.TXT, puis l'enleve.
echo "Bonjour $1" ; echo "Voici le shell."

# variables, calcul, test
n=0
echo "debut" > EX.TXT
while test $n -lt 12
do
  let n=n+1
  if [ $n -eq 2 ]; then continue; fi
  if [ $n -gt 9 ]
  then
    break
  elif test $n = 5
  then
    echo "ligne cinq" >> EX.TXT
  else
    echo "ligne $n" >> EX.TXT
  fi
done

# && et || : une erreur ici n'arrete pas le script
true && echo "EX.TXT est fait" || echo "EX.TXT manque"
test -f PAS.LA || echo "PAS.LA : absent (code $?)"
false && echo "jamais"

# for, avec des mots et un joker
for m in un deux "trois et demi"; do echo "mot : $m"; done
for f in EX.* ; do
  if test -d $f ; then echo "$f : un dossier" ; else echo "$f : un fichier" ; fi
done

# tubes et filtres
cat EX.TXT | head -n 3
cat EX.TXT | grep -c ligne
cat EX.TXT | tail -n 4 | wc
let somme=(n+1)*2 ; echo "somme = $somme"

# une page a la fois (Espace : la suite, q : la fin)
cat EX.TXT | more

echo "Ton nom ? (puis Entree)"
read nom || true
if test -n "$nom" ; then echo "Au revoir $nom" ; else echo "Au revoir" ; fi
rm -f EX.TXT
