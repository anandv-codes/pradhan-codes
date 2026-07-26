# Coding Practices & Engineering Guidelines

> **Purpose**
>
> This document serves as the engineering standard for all projects. It defines coding conventions, architectural principles, project organization, and design practices that prioritize:
>
> - Readability
> - Maintainability
> - Scalability
> - Interview-quality engineering
> - Production readiness
> - Easy onboarding into large codebases
>
> These are guidelines, not rigid rules. Breaking them is acceptable when there is a clear reason.

---

# Engineering Philosophy

When making implementation decisions, optimize in this order:

```
Correctness
    ↓
Readability
    ↓
Maintainability
    ↓
Testability
    ↓
Performance
```

Performance optimizations should only be introduced when measurements justify them.

---

# Core Engineering Principles

## 1. Write Code for Humans

Code is read far more often than it is written.

Every function should answer:

> Can another developer understand this without asking me?

Avoid clever code.

Prefer explicit logic over condensed one-liners.

Good:

```csharp
var eligibleUsers = GetEligibleUsers(users);
var rankedUsers = RankUsers(eligibleUsers);

return rankedUsers
    .Take(MaxUsers)
    .Select(MapToDto)
    .ToList();
```

Instead of deeply chained LINQ performing multiple responsibilities.

---

## 2. Single Responsibility Principle (SRP)

Every class should have **one reason to change**.

Bad

```
OrderService

• Save Order
• Validate
• Send Email
• Generate Invoice
• Update Inventory
```

Good

```
OrderService
ValidationService
InventoryService
InvoiceService
EmailService
```

---

## 3. Open Closed Principle

New functionality should be added by extension rather than modifying existing code.

Bad

```csharp
if(type == "pdf")
...

if(type == "excel")
...

if(type == "csv")
...
```

Better

```
IExporter

PdfExporter
CsvExporter
ExcelExporter
```

---

## 4. Liskov Substitution

Child classes should be usable anywhere the parent class is expected.

Never create subclasses that violate expected behavior.

---

## 5. Interface Segregation

Prefer multiple focused interfaces over one large interface.

Bad

```
IAnimal

Walk()
Fly()
Swim()
```

Good

```
IWalker
IFlyer
ISwimmer
```

---

## 6. Dependency Inversion

Depend on abstractions rather than implementations.

```
Controller

↓

IOrderService

↓

OrderService

↓

IOrderRepository

↓

SqlOrderRepository
```

---

## 7. DRY

Don't Repeat Yourself.

If identical logic exists in multiple places:

- Extract helper
- Extract method
- Extract service

However—

Do not create abstractions after only one usage.

---

## 8. KISS

Keep It Simple.

Simple code wins.

Don't introduce patterns simply because they exist.

---

## 9. YAGNI

You Aren't Gonna Need It.

Don't build hypothetical future functionality.

Implement only today's requirements.

---

## 10. Composition over Inheritance

Prefer

```
Car

has Engine
```

instead of

```
SportsCar
↓

LuxurySportsCar
↓

ElectricLuxurySportsCar
```

Composition scales much better.

---

# Function Guidelines

## Small Functions

Aim for

```
5–30 lines
```

Each function should perform one logical operation.

---

## Avoid Boolean Parameters

Bad

```csharp
Save(user, true);
```

Good

```csharp
CreateUser(user);

UpdateUser(user);
```

---

## Avoid Long Parameter Lists

Bad

```csharp
CreateOrder(
name,
address,
phone,
city,
country,
zip,
coupon,
discount)
```

Good

```csharp
CreateOrder(CreateOrderRequest request)
```

---

## Prefer Early Returns

Instead of

```csharp
if(user != null)
{
    if(user.IsActive)
    {
        ...
    }
}
```

Prefer

```csharp
if(user == null)
    return;

if(!user.IsActive)
    return;

...
```

---

## Reduce Nesting

Maximum nesting depth should rarely exceed three.

Extract methods instead.

---

# Naming Conventions

## Variables

Use descriptive names.

Bad

```
temp

obj

val

x
```

Good

```
activeUser

invoiceAmount

customerCount

orderIndex
```

---

## Collections

Always plural.

```
users

orders

products
```

---

## Booleans

Prefix with

```
is

has

can

should

was
```

Examples

```
isEnabled

hasPermission

shouldRetry

canDelete
```

---

## Methods

Methods should be verbs.

```
CreateInvoice()

CalculateTax()

ValidateOrder()

SendNotification()
```

---

## Classes

Classes are nouns.

```
InvoiceService

UserRepository

EmailSender
```

---

## Interfaces (.NET)

```
ILogger

IRepository

IOrderService
```

---

## DTOs

```
CreateOrderRequest

OrderResponse

UserDto
```

---

## Async Methods

Always suffix

```
Async
```

Example

```csharp
GetUserAsync()
```

---

## Constants

Avoid magic values.

```csharp
const int MaxRetries = 3;
```

instead of

```csharp
retry == 3
```

---

# Comments

Comment **why**, not **what**.

Bad

```csharp
// increment i

i++;
```

Good

```csharp
// Retry because downstream API occasionally returns transient failures.
```

---

# Error Handling

Never swallow exceptions.

Bad

```csharp
catch(Exception)
{

}
```

Good

```csharp
catch(Exception ex)
{
    logger.LogError(ex);

    throw;
}
```

---

# Logging Guidelines

Logging is one of the most valuable production debugging tools.

Log:

- External API calls
- Database failures
- Important business events
- Authentication failures
- Unexpected exceptions

Avoid

- Logging every variable
- Logging passwords
- Logging secrets
- Logging PII

Example

```
INFO

Order created

WARN

Retry attempt 2

ERROR

Payment gateway timeout

FATAL

Application startup failure
```

---

# Factory Pattern

One pattern worth using early is **Factory**.

It removes large if/else chains and centralizes object creation.

## Example

Instead of

```csharp
if(provider == "Console")
    logger = new ConsoleLogger();

else if(provider == "File")
    logger = new FileLogger();

else
    logger = new DatabaseLogger();
```

Use

```
ILogger

↓

ConsoleLogger

↓

FileLogger

↓

DatabaseLogger

↓

LoggerFactory
```

Example

```csharp
ILogger logger = LoggerFactory.Create(LoggerType.File);
```

Benefits

- Easy extension
- Centralized creation
- Cleaner code
- Easier dependency injection

---

## Good Factory Candidates

Factories work well for objects with multiple interchangeable implementations.

Examples:

- Logging providers
- File parsers (CSV, JSON, XML)
- Notification providers (Email, SMS, Push)
- Payment gateways
- Authentication providers (OAuth, JWT, API Key)
- AI model providers (OpenAI, Gemini, Claude, Ollama)
- Storage providers (S3, Azure Blob, Local)
- Exporters (PDF, Excel, CSV)

Avoid factories for simple objects that only have one implementation.

---

# Dependency Injection

Prefer constructor injection.

```csharp
public OrderService(
    ILogger logger,
    IOrderRepository repository)
```

Avoid

```csharp
new SqlRepository()
```

inside business logic.

---

# Folder Structure

Avoid

```
Helpers

Utils

Misc

CommonStuff
```

These become dumping grounds.

---

## Small Projects

```
src

controllers
services
repositories
models
dtos
validators
middleware
config
```

---

## Medium Projects

```
features

users
orders
payments

common

infrastructure

configuration

shared
```

---

## Large Projects (Clean Architecture)

```
Api

Application

Domain

Infrastructure

Persistence

Shared

Tests
```

---

# File Organization

One class per file.

Prefer

```
OrderService.cs
```

instead of

```
Services.cs
```

---

# Class Size

Aim

100–300 lines.

Split responsibilities before files exceed ~500 lines.

---

# Method Ordering

Inside classes, keep methods organized.

Recommended order

```
Fields

Constructor

Public Methods

Private Methods

Helper Methods
```

---

# Request Flow

Typical request lifecycle

```
Client

↓

Controller

↓

Service

↓

Repository

↓

Database

↓

Repository

↓

Service

↓

Controller

↓

Client
```

Controllers remain thin.

Business logic belongs in Services.

---

# Architecture Rules

Controllers

- Receive HTTP requests
- Validate input
- Call services
- Return responses

Services

- Business logic
- Orchestrate workflows

Repositories

- Database interaction only

Models

- Domain entities

DTOs

- Network contracts

Validators

- Validation logic

---

# Git Practices

Commit messages should describe intent.

Good

```
Implement JWT authentication

Refactor payment validation

Fix invoice rounding issue
```

Bad

```
Update

Changes

Fix

asdf
```

---

# Code Review Checklist

Before every commit ask

- Is naming obvious?
- Can this function be smaller?
- Am I repeating logic?
- Are edge cases covered?
- Is error handling sufficient?
- Are logs meaningful?
- Would a new teammate understand this?

---

# Testing Mindset

Every feature should consider

Happy Path

Edge Cases

Failure Cases

Invalid Input

Null Values

Empty Collections

---

# Learning Large Repositories

Don't read files randomly.

Follow one request.

```
Program.cs

↓

Controller

↓

Service

↓

Repository

↓

Database

↓

Response
```

Then expand outward.

---

# Reading Strategy

1. Understand architecture
2. Understand one feature
3. Understand request flow
4. Understand business logic
5. Understand implementation details

---

# Common Design Patterns Worth Learning

These patterns appear frequently in interviews and production systems.

| Pattern    | Primary Use                                     |
| ---------- | ----------------------------------------------- |
| Factory    | Object creation                                 |
| Strategy   | Interchangeable algorithms                      |
| Repository | Data access abstraction                         |
| Adapter    | Integrate incompatible APIs                     |
| Decorator  | Add behavior without modifying classes          |
| Observer   | Event-driven updates                            |
| Builder    | Construct complex objects                       |
| Singleton  | Shared application-wide service (use sparingly) |
| Command    | Encapsulate actions or jobs                     |
| Mediator   | Reduce coupling between components              |

Learn them gradually. Don't force them into projects.

---

# General Rules

✔ Prefer readability over brevity

✔ Explicit is better than implicit

✔ One responsibility per function

✔ One responsibility per class

✔ Fail fast

✔ Log meaningful events

✔ Avoid premature optimization

✔ Minimize dependencies

✔ Keep layers independent

✔ Prefer immutable objects

✔ Use descriptive names

✔ Remove dead code

✔ Refactor continuously

✔ Leave code cleaner than you found it

---

# Definition of Done

A feature is considered complete only when:

- Functionality works
- Edge cases are handled
- Errors are logged appropriately
- Naming is clear
- Tests are updated
- No duplicated logic remains
- Architecture remains clean
- Documentation is updated if required
- Code review checklist passes

---

# Personal Engineering Goal

Write code that another developer can understand in minutes, modify confidently months later, and extend without fear. Favor simplicity, clear abstractions, and incremental improvement over cleverness. Every project should be slightly cleaner, more consistent, and more maintainable than the last.
