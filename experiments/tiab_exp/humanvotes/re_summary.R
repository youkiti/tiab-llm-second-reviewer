# Binomial-normal GLMM with a random intercept per review, using adaptive
# Gauss-Hermite quadrature with 25 points. re is the proportion in a typical
# review, with a Wald interval on the logit scale; re_avg is the model average
# over reviews. Its interval moves the intercept over its Wald interval with
# the between-review SD held at its estimate, leaving out uncertainty in that SD;
# re with its Wald interval is the summary to read.
# tau_zero flags a singular fit; unstable flags logit SD > 3;
# sparse flags fewer than 5 reviews with any miss on a sensitivity row;
# boundary_mass flags >= 10% all-zero/all-one reviews for other measures.
# single rows count votes (two per record), which are not independent within
# a record, so its interval is too narrow. With about ten reviews, intervals
# are wide. With only one eligible review, min2_review is NA and the constant
# proportion branch returns before fitting.
# Usage: Rscript re_summary.R <rules.csv> <out.csv> [review_id_to_exclude ...]

args <- commandArgs(trailingOnly = TRUE)
if (length(args) < 2) stop("usage: re_summary.R <rules.csv> <out.csv> [review_id_to_exclude ...]")
if (file.exists(args[2]) && !file.remove(args[2])) stop("cannot remove old output file")

suppressPackageStartupMessages(library(lme4))

wald <- function(est, se) plogis(est + c(0, -1, 1) * qnorm(0.975) * se)
# E[plogis(a + tau z)] for z ~ N(0, 1), by a fine grid on the normal quantiles.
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
              sd_logit = NA, tau_zero = NA, unstable = NA, boundary_mass = NA, sparse = NA, note = "")
  if (length(unique(y / m)) == 1) {
    res$note <- "not fitted: the proportion is the same in every review"
    return(res)
  }
  d <- data.frame(id = id, y = y, m = m)
  msgs <- character(0)
  fit <- withCallingHandlers(
    tryCatch(
      glmer(cbind(y, m - y) ~ 1 + (1 | id), data = d, family = binomial, nAGQ = 25,
            # One binomial row per review carries the information for its random intercept;
            # lme4's default check counts rows, not binomial trials, so it is switched off.
            control = glmerControl(optimizer = "bobyqa", optCtrl = list(maxfun = 2e5),
                                   check.nobs.vs.nRE = "ignore", check.nobs.vs.nlev = "ignore")),
      error = function(e) { msgs <<- c(msgs, paste("error:", conditionMessage(e))); NULL }
    ),
    warning = function(w) { msgs <<- c(msgs, conditionMessage(w)); invokeRestart("muffleWarning") },
    message = function(m) { msgs <<- c(msgs, trimws(conditionMessage(m))); invokeRestart("muffleMessage") }
  )
  res$note <- paste(unique(msgs), collapse = " | ")
  if (is.null(fit)) return(res)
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

rules <- read.csv(args[1], stringsAsFactors = FALSE, colClasses = c(review_id = "character"))
excluded <- if (length(args) > 2) unique(args[3:length(args)]) else character(0)
if (any(!excluded %in% rules$review_id)) stop("unknown exclusion review id")
subsets <- list(all = rules)
if (length(excluded)) {
  subsets[[paste0("without:", paste(excluded, collapse = "+"))]] <- rules[!rules$review_id %in% excluded, ]
}
keys <- unique(rules[c("set", "rule")])
keys <- keys[order(keys$set, keys$rule), ]
rows <- list()
for (reviews_set in names(subsets)) {
  for (j in seq_len(nrow(keys))) {
    d <- subsets[[reviews_set]]
    d <- d[d$set == keys$set[j] & d$rule == keys$rule[j], ]
    d <- d[order(d$review_id), ]
    for (measure in c("sens_final", "selected")) {
      y <- if (measure == "sens_final") d$tp_final else d$selected
      m <- if (measure == "sens_final") d$r_final else d$n
      if (any(m > 0)) {
        result <- fit_prop(d$review_id, y, m, measure)
      } else {
        # Retain the same fields even when the set has no eligible reviews.
        result <- fit_prop("empty", 0, 1, measure)
        result[] <- lapply(result, function(x) NA)
        result[c("reviews", "events", "total", "at_one", "at_zero")] <- 0
        result$note <- "not fitted: no reviews with a positive denominator"
      }
      rows[[length(rows) + 1]] <- as.data.frame(c(
        list(reviews_set = reviews_set, set = keys$set[j], rule = keys$rule[j], measure = measure),
        result), stringsAsFactors = FALSE)
    }
  }
}
write.csv(do.call(rbind, rows), args[2], row.names = FALSE, na = "", fileEncoding = "UTF-8")
