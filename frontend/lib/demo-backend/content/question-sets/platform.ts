import { ask, part, type Paper } from "../types";
import { engineeringLead } from "./shared";

/** Platform Engineer, Managerial, at a manufacturer. */
export const PLATFORM: Paper = {
  conceptual: [
    ask("AWS", "A server in a private network needs to read files from object storage without the traffic crossing the public internet. What do you use?", "A private endpoint for the storage service inside the network", "The endpoint keeps the traffic on the provider's own network and needs no public address.", ["A public address on the server with a firewall rule"]),
    ask("AWS", "Which of these limit the damage if a server's credentials leak? Choose every correct answer.", ["A role with only the actions the server needs", "Credentials that expire within hours", "An alert on use from an unknown place"], "Narrow, short-lived and watched credentials each reduce what a leak can do.", ["One shared key that is changed every year"]),
    ask("Infrastructure as code", "Somebody changed a firewall rule by hand. What happens the next time the code is applied?", "The tool shows the difference and would put the rule back as the code says", "The code is the stated truth, so a change by hand shows as a difference.", ["Nothing, because the tool only creates new things", "The tool fails and must be started again from an empty state"]),
    ask("Infrastructure as code", "Two engineers apply the same code at the same time. What protects the environment?", "A lock on the shared state, so that the second waits", "Without the lock both could write the state and leave it wrong.", ["A rule that only one engineer may hold the code"]),
    ask("Observability", "Which signal shows best that people on the plant floor are affected?", "The share of their requests that fail or take too long", "It measures what a person sees, not what a machine reports about itself.", ["The processor use of each server", "The number of log lines written in a minute"]),
    ask("Observability", "An alert fires forty times a week and nobody acts on it. What is the right change?", "Remove it or rewrite it so that it fires only when somebody must act", "An alert that asks for no action teaches people to ignore the next one.", ["Send it to more people so that somebody acts"]),
    ask("Python", "What does this script do if the second host does not answer?", "It stops with an error and never checks the third host", "Nothing catches the error, so the loop ends at the second host.", ["It prints an error for the second host and goes on to the third"], {
      language: "python",
      text: "for host in hosts:\n    response = requests.get(health_url(host), timeout=2)\n    print(host, response.status_code)",
    }),
    ask("Incident response and on-call", "What is the first aim during an incident?", "Get the service working again for the people who use it", "The cause can be studied once people can work.", ["Find the cause before anything is changed"]),
    ask("Containers and clusters", "A container is restarted every few minutes with no error in its own log. Where do you look first?", "At its memory limit and the reason given for the last stop", "A container that passes its memory limit is stopped from outside, so its log says nothing.", ["At the network rules between containers", "At the version of the base image"]),
    ask("Deployment pipelines", "Which of these belong in a pipeline before a release to a plant? Choose every correct answer.", ["The tests of the change itself", "A trial on a copy of the plant's setup", "A way back that has been tried"], "The release is safe when it was tested on the same setup and can be undone.", ["A sign-off from every manager at the plant"]),
  ],
  cases: [
    {
      title: "An update on the night shift",
      situation:
        "Saffron's plants run their labelling system through the night. A release goes out at eleven. At half past eleven one plant reports that labels print without batch numbers. Goods without a batch number cannot leave the building, and trucks load at five.",
      parts: [
        part("Deployment pipelines", "execution", "Restoring service first", "What do you do in the first ten minutes?", [
          "Put the previous version back at that plant and stop the release to the others",
          "Ask the plant to write batch numbers by hand while you look for the fault",
        ], "The earlier version works, and stopping the release keeps the fault to one plant."),
        part("Clear writing", "stakeholders", "Keeping the plant informed", "Whom do you tell, and when?", [
          "Tell the shift lead at once what happened and when labels will be right, then send an update every half hour",
          "Tell the plant manager in the morning, with a full account",
        ], "The shift lead has to decide what to load, and can do so only with a time."),
        part("Observability", "depth", "Catching the fault before a person does", "Which check would have found this?", [
          "A check after each release that prints a test label and reads its batch number",
          "A longer trial of each release in the office",
        ], "It tests the thing that the plant depends on, in the place where it runs."),
      ],
    },
    {
      title: "Four plants, four ways of deploying",
      situation:
        "Each of the four plants has its own scripts, written by people who have since left. One plant copies files by hand. The head of technology wants a single pipeline within the year. The plant leads fear a stoppage.",
      parts: [
        part("Deployment pipelines", "delivery", "Ordering a long change", "Where do you begin?", [
          "Take the plant with the simplest setup, move it fully, and use what you learned to plan the others",
          "Begin with the plant that has the most faults",
          "Write the whole pipeline first and move all four on one weekend",
        ], "One full move proves the method while the risk is small."),
        part("Infrastructure as code", "depth", "Bringing hand-made systems into code", "The scripts and the running servers do not match. What do you trust?", [
          "Record what is running, bring it into code without changing it, and then change it through the code",
          "Trust the scripts, because somebody wrote them on purpose",
          "Rebuild each server from the scripts and fix what breaks",
        ], "The running system is what the plant depends on, so it is the starting point."),
        part("Technical writing", "sustain", "Leaving something others can run", "How will a plant recover when you are not there?", [
          "Write the recovery steps with the people on shift and have them carry the steps out once while you watch",
          "Write a full manual and put it on the shared drive",
        ], "Steps that a shift has already carried out will work at three in the morning."),
        part("AWS", "scale", "Choosing what to share", "What should the four plants share?", [
          "Share the pipeline and the base setup, and keep each plant's running systems apart so that one cannot stop another",
          "Share one environment for all four, to save cost",
          "Share nothing, so that no plant depends on another",
        ], "Shared tools save work, and separate systems keep a fault in one place."),
      ],
    },
    {
      title: "The monthly bill has doubled",
      situation:
        "The cloud bill has doubled in five months while production has stayed level. The finance lead asks for a cut of a third by next month. Several engineers say that everything running is needed.",
      parts: [
        part("AWS", "impact", "Finding where money goes", "What do you do first?", [
          "Break the bill down by system and owner, and look at the few items that explain most of the rise",
          "Turn off everything that has no owner's name on it",
          "Buy a one year commitment for a lower rate",
        ], "A few items usually explain the rise, and a cut without that knowledge breaks something."),
        part("AWS", "model", "Speaking the finance team's language", "The largest item is test systems left on at night. How do you answer finance?", [
          "Give the saving, the date it starts and what will change for the teams, and show the figure each month",
          "Explain how the test systems work and why they grew",
        ], "Finance needs an amount and a date that it can plan with."),
      ],
    },
    {
      title: "A machine supplier wants a connection",
      situation:
        "A supplier of packing machines offers to watch the machines from its own office and warn of faults. It needs a permanent connection into the plant network. The plant lead is keen, because stoppages are costly.",
      parts: [
        part("AWS", "sector", "Weighing uptime against exposure", "What is your answer?", [
          "Agree to a connection that only sends machine readings out, through a point you control, and review it together after three months",
          "Refuse, because no outside party should reach the plant network",
          "Agree to the supplier's standard connection and change the password often",
        ], "The plant gains the warning and nobody gains a way in."),
        part("Observability", "stage", "Building in proportion", "The supplier also offers a large monitoring product. The team has four people. What do you do?", [
          "Use the readings in the tools the team already runs, and look again when there is somebody to look after more",
          "Buy it now, because the plants will grow",
        ], "A tool nobody has time to run adds work and no warning."),
        part("Incident response and on-call", "agenda", "Joining a plan to the plant's goal", "The company's goal this year is fewer stoppages. How do you use the readings?", [
          "Agree with the plant leads which three faults stop the line most, and alert only on those",
          "Collect every reading and decide later",
        ], "The work follows the goal when it starts with the faults that stop the line."),
      ],
    },
    ...engineeringLead("Incident response and on-call", "Technical writing", "Technical writing", "Clear writing"),
  ],
  coding: [],
};
