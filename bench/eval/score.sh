#!/usr/bin/env bash
# Usage: score.sh <out>. Markdown table from <out>/results.tsv: check passes / runs and median seconds
# per probe and condition. A run dir with rubric.score (0 or 1) also counts for the combined score.
set -euo pipefail

if [[ "$#" -ne 1 || ! -f "${1}/results.tsv" ]]; then
  echo "usage: score.sh <out>   (<out>/results.tsv must exist)" >&2
  exit 2
fi
out=$(cd "${1}" && pwd -P)

# Add the judge's score (or '-') to every row, then aggregate.
rows=$(
  tail -n +2 "${out}/results.tsv" | while IFS=$'\t' read -r probe cond rep check_rc _ seconds _; do
    rubric=-
    if [[ -f "${out}/${probe}/${cond}-${rep}/rubric.score" ]]; then
      rubric=$(tr -d '[:space:]' <"${out}/${probe}/${cond}-${rep}/rubric.score")
    fi
    printf '%s\t%s\t%s\t%s\t%s\n' "${probe}" "${cond}" "${check_rc}" "${seconds}" "${rubric}"
  done
)

perl -e '
  my (%n, %pass, %comb, %judged, %secs, %probes);
  for my $line (split /\n/, $ARGV[0]) {
    my ($p, $c, $rc, $s, $r) = split /\t/, $line;
    for my $key ("$p\t$c", "TOTAL\t$c") {
      $n{$key}++;
      push @{$secs{$key}}, $s;
      $pass{$key}++ if $rc == 0;
      if ($r =~ /^[01]$/) { $judged{$key}++; $comb{$key}++ if $rc == 0 && $r == 1; }
    }
    $probes{$p} = 1;
  }
  sub median { my @v = sort { $a <=> $b } @_; return "-" unless @v;
    my $m = int(@v / 2); return @v % 2 ? $v[$m] : ($v[$m - 1] + $v[$m]) / 2; }
  sub cell {
    my ($key) = @_;
    return ("-", "-") unless $n{$key};
    my $t = ($pass{$key} // 0) . "/" . $n{$key};
    $t .= " (combined " . ($comb{$key} // 0) . "/" . $judged{$key} . " judged)" if $judged{$key};
    return ($t, sprintf("%.1f", median(@{$secs{$key}})));
  }
  print "| Probe | Without: check | Without: median s | With: check | With: median s |\n|---|---|---|---|---|\n";
  for my $p ((sort keys %probes), "TOTAL") {
    my @wo = cell("$p\twithout"); my @w = cell("$p\twith");
    my $name = $p eq "TOTAL" ? "**Total**" : $p;
    print "| $name | $wo[0] | $wo[1] | $w[0] | $w[1] |\n";
  }
' -- "${rows}"
