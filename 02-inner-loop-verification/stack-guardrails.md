# Stack guardrails and fast inner-loop CI

Last verified: 2026-12-27

Fast, deterministic boundary checks and local integration loops turn architectural drift into an immediate compiler or test failure.

## 1. Java, Kotlin, Maven, Gradle, and Spring Boot

| Concern | Tools | Licence | Notes |
|---|---|---|---|
| Architecture boundaries | [ArchUnit](https://github.com/TNG/ArchUnit), [Konsist](https://github.com/LemonAppDev/konsist), [Spring Modulith](https://github.com/spring-projects/spring-modulith) | Apache-2.0 | JUnit bytecode rules (Java), Kotlin PSI/AST rules, and Spring module/event verification |
| Static & null safety | [Apache NullAway](https://github.com/apache/nullaway) (fka `uber/NullAway`), [Error Prone](https://github.com/google/error-prone), [Detekt](https://github.com/detekt/detekt) | Apache-2.0 | `<10%` build overhead NPE checks; Detekt 2.0 is still alpha |
| Deterministic refactors | [OpenRewrite](https://github.com/openrewrite/rewrite) | Apache-2.0 (core/JVM) | LST migrations beat brittle LLM regex; newer non-JVM/enterprise packs are MSAL/MPL |
| Fast loop & real deps | [mvnd](https://github.com/apache/maven-mvnd), Gradle `--configuration-cache --build-cache`, [Testcontainers](https://github.com/testcontainers/testcontainers-java) + Spring Boot `@ServiceConnection` | Apache-2.0 / MIT | Persistent build daemons + ephemeral Postgres/Kafka/Redis with zero mocks |

```java
// ArchUnit: fail the agent's build immediately if domain imports Spring/JPA
@ArchTest
static final ArchRule domainMustStayPure = noClasses()
    .that().resideInAPackage("..domain..")
    .should().dependOnClassesThat()
    .resideInAnyPackage("org.springframework..", "jakarta.persistence..", "..adapter..")
    .because("Keep domain framework-free; wire DB/HTTP via outbound ports in ..adapter..");
```

## 2. JavaScript, TypeScript, and React

| Concern | Tools | Licence | Notes |
|---|---|---|---|
| Fast typecheck & lint | [TypeScript 7+](https://github.com/microsoft/TypeScript) (native Go `tsc`), [Oxlint](https://github.com/oxc-project/oxc), [Biome](https://github.com/biomejs/biome) | Apache-2.0 / MIT | `typescript-go` graduated into TS 7+; Oxlint has stable `--type-aware` linting |
| Boundaries & dead code | [dependency-cruiser](https://github.com/sverweij/dependency-cruiser), [eslint-plugin-boundaries](https://github.com/javierbrea/eslint-plugin-boundaries), [Knip](https://github.com/webpro-nl/knip) | MIT / ISC | `Knip` catches unused files, exports, and deps left behind by agents |
| Fast tests & UI proof | [Vitest](https://github.com/vitest-dev/vitest), [Playwright](https://github.com/microsoft/playwright), [Turborepo](https://github.com/vercel/turborepo) | MIT / Apache-2.0 | Granular `--changed` runs, Playwright traces/screenshots, content-hashed caching |

## 3. Infrastructure, IaC, and fast CI iterations

| Concern | Tools | Licence | Notes |
|---|---|---|---|
| Declarative IaC & lint | [OpenTofu](https://github.com/opentofu/opentofu), [TFLint](https://github.com/terraform-linters/tflint) | MPL-2.0 / MPL-2.0 + BUSL-1.1 | Pipe `tofu show -json tfplan` into policy gates before `apply`; TFLint binaries carry BUSL-1.1 files |
| Policy & misconfig gates | [Conftest](https://github.com/open-policy-agent/conftest) (OPA Rego), [Trivy](https://github.com/aquasecurity/trivy), [Checkov](https://github.com/bridgecrewio/checkov) | Apache-2.0 | Deterministic checks on plans, K8s manifests, Dockerfiles, and SBOMs |
| Local = CI & cloud mocks | [Dagger](https://github.com/dagger/dagger) (`v1.0+`), [act](https://github.com/nektos/act), [kind](https://github.com/kubernetes-sigs/kind), [K3s](https://github.com/k3s-io/k3s), [Moto](https://github.com/getmoto/moto) | Apache-2.0 / MIT | BuildKit-cached local CI; **`localstack/localstack` was archived Mar 2026** (proprietary unified image, non-commercial Hobby tier)—use `Moto` or Testcontainers |

```rego
# Conftest (OPA Rego v1): block false, null, or omitted storage_encrypted before tofu apply
package main
import rego.v1
deny contains msg if {
  some rc in input.resource_changes
  rc.type == "aws_db_instance"
  object.get(rc.change.after, "storage_encrypted", false) != true
  msg := sprintf("RDS '%s' must set storage_encrypted = true", [rc.address])
}
```
