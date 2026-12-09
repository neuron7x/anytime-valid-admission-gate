# every line is a true arithmetic claim, and there are exactly four
n=0
while read -r line; do n=$((n + 1)); [ "$(( $line ))" -eq 1 ] || exit 1; done < "$1"
[ "$n" -eq 4 ] || exit 1
