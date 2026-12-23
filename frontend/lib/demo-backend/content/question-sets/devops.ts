import { ask, part, type Paper } from "../types";
import { engineeringLead } from "./shared";

/** Site Reliability Engineer, Managerial. */
export const DEVOPS: Paper = {
  conceptual: [
    ask("AWS", "A service must go on working if one data centre of a region fails. What is the least it needs?", "Copies running in at least two zones, behind a balancer that checks them", "The balancer sends people to the copy that still answers.", ["A larger server in one zone and a nightly backup"]),
    ask("AWS", "Which of these protect a database against a mistaken delete? Choose every correct answer.", ["Backups that can restore to a chosen minute", "A restore that has been practised", "Delete rights held by very few people"], "The backup, the practice and the limit on rights each cover a different failure.", ["A second copy that follows every change at once"]),
    ask("AWS", "A function works in testing and times out in production when it calls a database. What is the likely cause?", "It has no route or permission to reach the private network where the database is", "A missing route shows as a wait and not as a refusal.", ["The database is too small for the number of calls"]),
    ask("AWS", "Traffic triples for two hours each evening. What fits it best?", "Capacity that grows on a schedule before the peak and shrinks after it", "The peak is known, so capacity can be ready before people arrive.", ["Capacity that grows only when servers are already full"]),
    ask("Observability", "What does an error budget give a team?", "An agreed amount of failure that decides when to slow releases and when to go on", "It turns an argument about risk into a rule that both sides accepted.", ["A target of no failures in a month"]),
    ask("Observability", "One request in a hundred is very slow, yet the average looks fine. What do you watch?", "The slowest one in a hundred, tracked over time", "An average hides the people who wait longest.", ["The average over a longer period"]),
    ask("Observability", "What connects one person's slow page to the service that caused it?", "A trace that carries one identifier through every service", "The identifier joins the steps, so the slow one is visible.", ["A log file from the web server"]),
    ask("Incident response", "Who should lead an incident?", "One named person who coordinates and does not fix", "Somebody has to keep the whole picture while others work.", ["The most senior engineer who is awake"]),
    ask("Incident response", "Which of these belong in a review after an incident? Choose every correct answer.", ["What people knew at each point", "Which safeguard should have caught it", "Actions, each with an owner and a date"], "The review explains the decisions and changes the system.", ["The name of the person who caused it"]),
    ask("Incident response", "What does this alert rule do?", "It fires when more than two in a hundred requests fail for ten minutes in a row", "The rule needs the failure share to stay above the line for the whole ten minutes.", ["It fires as soon as two requests fail"], {
      language: "yaml",
      text: "expr: rate(errors[5m]) / rate(requests[5m]) > 0.02\nfor: 10m\nlabels:\n  severity: page",
    }),
  ],
  cases: [
    {
      title: "Half the depots cannot sign in",
      situation:
        "At seven in the morning half of the depots cannot sign in. The sign-in service looks healthy. A certificate was renewed last night, and the engineer who renewed it is on a flight. Forty depots start loading at eight.",
      parts: [
        part("Incident response", "execution", "Working from evidence in an incident", "What do you do first?", [
          "Name a lead, compare a depot that works with one that does not, and test the certificate as the first suspect",
          "Put last night's certificate back straight away",
        ], "The comparison takes a minute and shows whether the certificate is the cause."),
        part("Clear writing", "stakeholders", "Telling people what to do meanwhile", "What do the depots hear from you at quarter past seven?", [
          "Say what is failing, that paper loading sheets are to be used from eight, and when they will hear again",
          "Say that the team is looking into a sign-in problem",
        ], "A depot needs an instruction and a time, not only a status."),
        part("Observability", "depth", "Seeing a failure from the outside", "Every dashboard was green. What was missing?", [
          "Add a sign-in test that runs from outside the network, from the places depots use",
          "Add more detail to the dashboards of the sign-in service",
        ], "A service can be healthy inside while the way to it is broken."),
      ],
    },
    {
      title: "Releases on a Friday",
      situation:
        "The product teams want to release at any time. The operations director wants no releases after Thursday noon, after two bad weekends. Both have written to you.",
      parts: [
        part("Observability", "leadership", "Replacing an argument with a rule", "What do you propose?", [
          "Let a team release whenever its service is inside its error budget and can roll back alone, and pause it when it is not",
          "Keep the Thursday limit for three months and then look again",
        ], "The rule rewards safe teams and stops risky ones, whatever the day."),
        part("AWS", "delivery", "Making a release easy to undo", "What do you build first to make this work?", [
          "Build a release that reaches a small share of depots, checks itself and goes back without a person",
          "Build a calendar that shows every planned release",
        ], "Most of the harm goes away when a bad release undoes itself."),
        part("Incident response", "sustain", "Learning from two bad weekends", "What do you do with the two bad weekends?", [
          "Review both together, find what they share, and give the fix an owner and a date",
          "Ask each team to write its own report",
        ], "Two incidents with one cause need one fix that somebody owns."),
      ],
    },
    {
      title: "On-call is wearing people out",
      situation:
        "Five engineers share on-call. Last month they were woken on eighteen nights. One has asked to leave the rota. Most of the calls came from two old services that nobody plans to replace.",
      parts: [
        part("Observability", "impact", "Cutting the noise at its source", "Where do you start?", [
          "List every call by cause, and fix or remove the few causes behind most of them before anything else",
          "Add two people to the rota",
        ], "A few causes make most of the noise, and more people would only share it."),
        part("AWS", "stage", "Investing where it pays", "The two old services need three weeks of work. The company is growing fast. What do you say?", [
          "Show the nights and the hours they cost, and ask for the three weeks before the next depots are added",
          "Do the work in spare hours across the year",
        ], "Growth would multiply the cost, so the work is cheapest now."),
      ],
    },
    {
      title: "Ten new depots by June",
      situation:
        "Northwind will open ten depots by June. Each one needs sign-in, scanners and a link to the planning system. The last depot took five weeks to set up, mostly by hand.",
      parts: [
        part("AWS", "scale", "Turning a project into a repeatable step", "How do you prepare?", [
          "Write the setup of one depot as code, time it on the first two, and correct it before the other eight",
          "Hire a contractor to set up the ten depots by hand",
        ], "The effort is spent once, and each depot after that is quicker and the same."),
        part("Incident response", "sector", "Knowing how a depot works", "Which hour of the day do you avoid for the change, and how do you know?", [
          "Ask the depot leads when trucks are loaded and plan around those hours at each site",
          "Plan every change for midnight, because systems are quiet then",
        ], "A depot may load at midnight, and only its lead knows."),
        part("Observability", "model", "Connecting reliability to the service sold", "Which measure do you show the leadership team?", [
          "Show how many trucks left late because of a system, month by month",
          "Show the uptime of each service",
        ], "Late trucks are what the customer pays for and sees."),
        part("AWS", "agenda", "Sequencing against the company's plan", "Finance asks you to cut cloud cost in the same half year. What do you answer?", [
          "Offer the savings that come from the same clean-up, and state which ones must wait until the depots are open",
          "Take on both in full and ask for overtime",
        ], "One plan serves both goals, and the limits are said aloud."),
      ],
    },
    ...engineeringLead("Incident response", "AWS", "Ownership", "Clear writing"),
  ],
  coding: [],
};
