# Random-effects summaries of per-review proportions for the external validation
# (docs/experiment_plan_external61.md 7; method of docs/pre_registration_exploration.md 3.9).
#
# Not used for pass/fail (plan 6). The model and the flags are those of the 3.9 script
# (simulation/results/searchbench-20261001/stage5-ex014513/re-proportions/re_ma.R), with the
# input set read from a file instead of being hard-coded:
#
# Model   : binomial-normal GLMM with a random intercept per review,
#           logit(p_i) = a + u_i, u_i ~ N(0, tau^2), lme4::glmer, adaptive Gauss-Hermite
#           quadrature with 25 points, optimizer bobyqa.
# Summary : re = plogis(a), the proportion in a review whose random effect is 0, with a Wald
#           interval on the logit scale. re_avg = E[plogis(a + tau z)] is printed as in 3.9.
# Flags   : sparse (sensitivity with fewer than 5 reviews that miss anything), boundary_mass
#           (non-sensitivity measure with 10% or more of reviews at exactly 0 or 1), tau_zero
#           (isSingular), unstable (logit SD > 3), note (every warning or message from the fit).
#           Which flags suppress the estimate is decided in tiab_sim/external61.py (plan 7).
#
# Usage   : Rscript re_glmm.R <input.csv> <output.csv>
#           input columns: procedure, measure, review, y, m (one row per procedure, measure and
#           review). The output file is removed first; judge success by the output file, since
#           Rscript on this machine can return a non-zero exit status after success.

suppressPackageStartupMessages(library(lme4))

args <- commandArgs(trailingOnly = TRUE)
stopifnot(length(args) == 2)
INPUT <- args[[1]]
OUTPUT <- args[[2]]
unlink(OUTPUT)

wald <- function(est, se) plogis(est + c(0, -1, 1) * qnorm(0.975) * se)
GRID <- qnorm((seq_len(20000) - 0.5) / 20000)
avg <- function(a, tau) mean(plogis(a + tau * GRID))

fit_prop <- function(id, y, m, measure) {
  keep <- m > 0
  id <- id[keep]; y <- y[keep]; m <- m[keep]
  stopifnot(!anyDuplicated(id), all(y >= 0), all(y <= m), all(y == round(y)), all(m == round(m)))
  res <- list(reviews = length(id), events = sum(y), total = sum(m), pooled = sum(y) / sum(m),
              mean_review = mean(y / m), median_review = median(y / m),
              q1_review = quantile(y / m, 0.25, names = FALSE), q3_review = quantile(y / m, 0.75, names = FALSE),
              min_review = min(y / m), min2_review = sort(y / m)[2], max_review = max(y / m),
              at_one = sum(y == m), at_zero = sum(y == 0),
              re = NA, re_lo = NA, re_hi = NA, re_avg = NA, re_avg_lo = NA, re_avg_hi = NA,
              sd_logit = NA, tau_zero = NA, unstable = NA, boundary_mass = NA, sparse = NA,
              fitted = FALSE, note = "")
  if (length(unique(y / m)) == 1) {
    res$note <- "not fitted: the proportion is the same in every review"
    return(res)
  }
  d <- data.frame(id = id, y = y, m = m)
  msgs <- character(0)
  fit <- withCallingHandlers(
    tryCatch(
      glmer(cbind(y, m - y) ~ 1 + (1 | id), data = d, family = binomial, nAGQ = 25,
            control = glmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 2e5),
                                   check.nobs.vs.nRE = "ignore", check.nobs.vs.nlev = "ignore")),
      error = function(e) { msgs <<- c(msgs, paste("error:", conditionMessage(e))); NULL }
    ),
    warning = function(w) { msgs <<- c(msgs, conditionMessage(w)); invokeRestart("muffleWarning") },
    message = function(m) { msgs <<- c(msgs, trimws(conditionMessage(m))); invokeRestart("muffleMessage") }
  )
  res$note <- paste(unique(msgs), collapse = " | ")
  if (is.null(fit)) return(res)
  res$fitted <- TRUE
  a <- fixef(fit)[[1]]
  se <- sqrt(diag(as.matrix(vcov(fit))))[[1]]
  s <- wald(a, se)
  res$re <- s[1]; res$re_lo <- s[2]; res$re_hi <- s[3]
  res$sd_logit <- attr(VarCorr(fit)$id, "stddev")[[1]]
  res$re_avg <- avg(a, res$sd_logit)
  res$re_avg_lo <- avg(a - qnorm(0.975) * se, res$sd_logit)
  res$re_avg_hi <- avg(a + qnorm(0.975) * se, res$sd_logit)
  res$tau_zero <- isSingular(fit)
  res$unstable <- res$sd_logit > 3
  res$sparse <- measure == "sens_final" && (res$reviews - res$at_one) < 5
  res$boundary_mass <- measure != "sens_final" && (res$at_one + res$at_zero) >= 0.1 * res$reviews
  res
}

d <- read.csv(INPUT, stringsAsFactors = FALSE)
stopifnot(all(c("procedure", "measure", "review", "y", "m") %in% names(d)), nrow(d) > 0)
rows <- list()
for (key in unique(paste(d$procedure, d$measure, sep = "\t"))) {
  parts <- strsplit(key, "\t", fixed = TRUE)[[1]]
  s <- d[d$procedure == parts[1] & d$measure == parts[2], ]
  r <- fit_prop(s$review, s$y, s$m, parts[2])
  rows[[length(rows) + 1]] <- data.frame(procedure = parts[1], measure = parts[2],
                                         as.data.frame(r, stringsAsFactors = FALSE),
                                         r_version = R.version.string,
                                         lme4_version = as.character(packageVersion("lme4")),
                                         stringsAsFactors = FALSE)
}
write.csv(do.call(rbind, rows), OUTPUT, row.names = FALSE)
