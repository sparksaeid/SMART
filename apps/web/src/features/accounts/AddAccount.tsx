/** Account wizard: broker, investor credentials, verification and save. */

import { ArrowLeft, CheckCircle2, ShieldCheck, Wallet } from "lucide-react";
import { useState } from "react";
import type { FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { Banner } from "../../design/primitives/Banner";
import { Badge } from "../../design/primitives/Badge";
import { Button } from "../../design/primitives/Button";
import { Card } from "../../design/primitives/Card";
import { TextField } from "../../design/primitives/TextField";
import { ApiError } from "../../lib/api";
import { formatNumber } from "../../lib/format";
import type {
  AccountClient,
  AccountCredentialsPayload,
  AccountRecord,
  AccountValidation,
} from "./types";

type Phase = "form" | "validating" | "verified" | "saving" | "done";
type ErrorKind = "auth" | "timeout" | "unavailable" | "limit" | "rate" | "generic";

interface FormErrors {
  server?: string;
  login?: string;
  password?: string;
}

interface AddAccountProps {
  client: AccountClient;
  token: string;
}

function errorKind(error: unknown): ErrorKind {
  if (!(error instanceof ApiError)) {
    return "generic";
  }
  switch (error.code) {
    case "broker_auth":
      return "auth";
    case "broker_timeout":
      return "timeout";
    case "broker_unavailable":
      return "unavailable";
    case "account_limit":
      return "limit";
    case "rate_limited":
      return "rate";
    default:
      return "generic";
  }
}

export function AddAccount({ client, token }: AddAccountProps) {
  const { t, i18n } = useTranslation();
  const navigate = useNavigate();
  const language = i18n.resolvedLanguage === "fa" ? "fa" : "en";
  const [phase, setPhase] = useState<Phase>("form");
  const [server, setServer] = useState("");
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<FormErrors>({});
  const [serverError, setServerError] = useState<ErrorKind | null>(null);
  const [validation, setValidation] = useState<AccountValidation | null>(null);
  const [account, setAccount] = useState<AccountRecord | null>(null);

  const busy = phase === "validating" || phase === "saving";

  const payload = (): AccountCredentialsPayload => ({
    broker: "aron",
    server: server.trim(),
    login: Number(login),
    password,
  });

  const validateForm = (): boolean => {
    const next: FormErrors = {};
    if (!server.trim()) {
      next.server = t("accounts.validation.server");
    }
    if (!/^\d{1,9}$/.test(login.trim()) || Number(login) <= 0) {
      next.login = t("accounts.validation.login");
    }
    if (!password) {
      next.password = t("accounts.validation.password");
    }
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const verify = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setServerError(null);
    if (!validateForm()) {
      return;
    }
    setPhase("validating");
    try {
      const result = await client.validate(token, payload());
      setValidation(result);
      setPhase("verified");
    } catch (error) {
      setServerError(errorKind(error));
      setPhase("form");
    }
  };

  const save = async () => {
    setServerError(null);
    setPhase("saving");
    try {
      const created = await client.create(token, payload());
      setAccount(created);
      setPhase("done");
    } catch (error) {
      setServerError(errorKind(error));
      setPhase("verified");
    }
  };

  const reset = () => {
    setPhase("form");
    setServer("");
    setLogin("");
    setPassword("");
    setValidation(null);
    setAccount(null);
    setErrors({});
    setServerError(null);
  };

  const money = (value: string) => formatNumber(Number(value), language);

  return (
    <div className="space-y-4">
      <Card className="p-5">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h1 className="text-title-2 font-semibold text-ink-1">{t("accounts.addTitle")}</h1>
            <p className="mt-1 text-body text-ink-2">{t("accounts.addSubtitle")}</p>
          </div>
          <Badge tone="accent">{t("accounts.investorOnly")}</Badge>
        </div>
        {phase !== "done" && (
          <p className="mt-3 text-caption text-ink-3">
            {t("accounts.step", { current: phase === "verified" ? 2 : 1, total: 2 })}
          </p>
        )}
      </Card>

      {serverError && (
        <Banner tone="negative" title={t(`accounts.errors.${serverError}Title`)}>
          {t(`accounts.errors.${serverError}Body`)}
        </Banner>
      )}

      {phase === "done" && account ? (
        <Card className="p-5 text-center">
          <CheckCircle2 className="mx-auto h-10 w-10 text-positive" aria-hidden />
          <h2 className="mt-3 text-headline font-semibold text-ink-1">{t("accounts.doneTitle")}</h2>
          <p className="mt-1 text-body text-ink-2">{t("accounts.doneBody")}</p>
          <p className="mt-3 text-caption text-ink-3">{t("accounts.maskedLogin")}</p>
          <p className="text-number-hero text-ink-1" dir="ltr">
            {account.login_masked}
          </p>
          <Button
            className="mt-5"
            fullWidth
            leadingIcon={<Wallet size={18} aria-hidden />}
            onClick={() => navigate(`/accounts/${account.id}/positions`)}
          >
            {t("accounts.viewPositions")}
          </Button>
          <Button className="mt-2" fullWidth variant="ghost" onClick={reset}>
            {t("accounts.addAnother")}
          </Button>
        </Card>
      ) : (phase === "verified" || phase === "saving") && validation ? (
        <Card className="p-5">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-6 w-6 text-positive" aria-hidden />
            <div>
              <h2 className="text-headline font-semibold text-ink-1">
                {t("accounts.verifiedTitle")}
              </h2>
              <p className="mt-1 text-body text-ink-2">{t("accounts.verifiedBody")}</p>
            </div>
          </div>
          <dl className="mt-4 grid grid-cols-2 gap-3 rounded-card bg-surface-2 p-3">
            <Summary label={t("accounts.maskedLogin")} value={validation.login_masked} ltr />
            <Summary label={t("accounts.currency")} value={validation.currency} />
            <Summary label={t("accounts.balance")} value={money(validation.balance)} ltr />
            <Summary label={t("accounts.equity")} value={money(validation.equity)} ltr />
            <Summary label={t("accounts.leverage")} value={`1:${validation.leverage}`} ltr />
            <Summary
              label={t("accounts.tradeAllowed")}
              value={validation.trade_allowed ? t("accounts.yes") : t("accounts.no")}
            />
          </dl>
          <Button
            className="mt-4"
            fullWidth
            leadingIcon={<ShieldCheck size={18} aria-hidden />}
            disabled={busy}
            onClick={() => void save()}
          >
            {phase === "saving" ? t("accounts.saving") : t("accounts.save")}
          </Button>
          <Button
            className="mt-2"
            fullWidth
            variant="ghost"
            disabled={busy}
            onClick={() => {
              setServerError(null);
              setPhase("form");
            }}
          >
            {t("accounts.edit")}
          </Button>
        </Card>
      ) : (
        <Card className="p-5">
          <form className="space-y-4" noValidate onSubmit={(event) => void verify(event)}>
            <div className="space-y-2">
              <p className="text-body font-medium text-ink-1">{t("accounts.broker")}</p>
              <div className="flex items-center justify-between gap-3 rounded-input border border-line bg-surface-2 px-3 py-3">
                <div>
                  <p className="text-body font-medium text-ink-1">{t("accounts.brokerAron")}</p>
                  <p className="text-caption text-ink-3">{t("accounts.brokerHint")}</p>
                </div>
                <Badge tone="neutral">MT5</Badge>
              </div>
            </div>

            <TextField
              label={t("accounts.server")}
              value={server}
              onChange={setServer}
              dir="ltr"
              autoComplete="off"
              placeholder={t("accounts.serverPlaceholder")}
              error={errors.server}
              disabled={busy}
              required
            />
            <TextField
              label={t("accounts.login")}
              value={login}
              onChange={setLogin}
              dir="ltr"
              inputMode="numeric"
              autoComplete="username"
              placeholder={t("accounts.loginPlaceholder")}
              error={errors.login}
              disabled={busy}
              required
            />
            <TextField
              label={t("accounts.password")}
              value={password}
              onChange={setPassword}
              type="password"
              dir="ltr"
              autoComplete="current-password"
              hint={t("accounts.passwordHint")}
              error={errors.password}
              disabled={busy}
              required
            />

            <Banner tone="info" title={t("accounts.investorOnly")}>
              {t("accounts.investorOnlyBody")}
            </Banner>

            <Button
              type="submit"
              fullWidth
              leadingIcon={<ShieldCheck size={18} aria-hidden />}
              disabled={busy}
            >
              {phase === "validating" ? t("accounts.verifying") : t("accounts.verify")}
            </Button>
            <Button
              type="button"
              fullWidth
              variant="ghost"
              leadingIcon={<ArrowLeft size={18} aria-hidden />}
              onClick={() => navigate(-1)}
            >
              {t("accounts.back")}
            </Button>
          </form>
        </Card>
      )}
    </div>
  );
}

function Summary({ label, value, ltr }: { label: string; value: string; ltr?: boolean }) {
  return (
    <div>
      <dt className="text-caption text-ink-3">{label}</dt>
      <dd className="text-body font-medium text-ink-1" dir={ltr ? "ltr" : undefined}>
        {value}
      </dd>
    </div>
  );
}
