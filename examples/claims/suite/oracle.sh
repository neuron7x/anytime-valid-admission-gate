# the reference: the same, and every number is below 100
n=0
while read -r line; do n=$((n + 1)); [ "$(( $line ))" -eq 1 ] || exit 1; done < "$1"
[ "$n" -eq 4 ] || exit 1
for t in $(tr -cs "0-9" " " < "$1"); do [ "$t" -lt 100 ] || exit 1; done
